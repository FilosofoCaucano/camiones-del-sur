"""
Mallas de pocas caras
=====================
Antes cada pieza del paisaje era un `Entity` de ursina y al final se fundían
con `combine()`. Con esferas de miles de caras por copa de árbol, armar el
mundo tardaba **casi un minuto** y dibujaba 300.000 triángulos.

Aquí las caras se escriben directamente en una lista y al final sale una sola
malla: el mundo entero se arma en alrededor de un segundo.

Cada cara lleva su normal, y es el sombreador (`world/shader.py`) el que la
ilumina. Por eso el camión se aclara y se oscurece de verdad al girar.

Convenios de ursina: Y hacia arriba y rumbo 0 = +Z. Vista de frente, una cara
va en sentido contrario a las agujas del reloj. Para no tener que pensar en
eso, `face` recibe un punto de dentro del cuerpo y le da la vuelta sola.
"""
from __future__ import annotations

import math
from array import array

from ursina import Entity, Mesh

from world.shader import air_shader

_ICO_T = (1.0 + math.sqrt(5.0)) / 2.0
_ICO_L = math.hypot(1.0, _ICO_T)
_ICO_V = [tuple(c / _ICO_L for c in v) for v in (
    (-1, _ICO_T, 0), (1, _ICO_T, 0), (-1, -_ICO_T, 0), (1, -_ICO_T, 0),
    (0, -1, _ICO_T), (0, 1, _ICO_T), (0, -1, -_ICO_T), (0, 1, -_ICO_T),
    (_ICO_T, 0, -1), (_ICO_T, 0, 1), (-_ICO_T, 0, -1), (-_ICO_T, 0, 1))]
_ICO_F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
          (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
          (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
          (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]


class MeshBuilder:
    def __init__(self):
        self.vertices = array("f")
        self.normals = array("f")
        self.colors = array("f")
        self._frames: list[tuple] = []
        self._frame = None

    # ------------------------------------------------------------------
    # Dónde se dibuja
    # ------------------------------------------------------------------
    def push(self, x=0.0, y=0.0, z=0.0, heading=0.0, scale=1.0) -> "MeshBuilder":
        """
        Todo lo que venga después se coloca aquí, girado y a escala.

        Se puede anidar: una torre dentro de una iglesia que ya está girada.
        """
        rad = math.radians(heading)
        s, k = math.sin(rad), math.cos(rad)
        self._frames.append(self._frame)
        if self._frame is not None:
            ox, oy, oz, s0, k0, e0 = self._frame
            x, z = (x * k0 + z * s0) * e0 + ox, (z * k0 - x * s0) * e0 + oz
            y = y * e0 + oy
            s, k = s * k0 + k * s0, k * k0 - s * s0
            scale *= e0
        self._frame = (x, y, z, s, k, scale)
        return self

    def pop(self) -> None:
        self._frame = self._frames.pop()

    @property
    def triangle_count(self) -> int:
        return len(self.vertices) // 9

    # ------------------------------------------------------------------
    # Caras
    # ------------------------------------------------------------------
    def face(self, points, color, inside=None, alpha=1.0) -> None:
        """Cara plana y convexa. `inside` es un punto de dentro del cuerpo."""
        a, b, c = points[0], points[1], points[2]
        ux, uy, uz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        vx, vy, vz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        largo = math.sqrt(nx * nx + ny * ny + nz * nz)
        if largo < 1e-9:
            return
        nx, ny, nz = nx / largo, ny / largo, nz / largo

        if inside is not None and (nx * (a[0] - inside[0]) + ny * (a[1] - inside[1])
                                   + nz * (a[2] - inside[2])) < 0:
            points = points[::-1]
            nx, ny, nz = -nx, -ny, -nz

        if self._frame is not None:
            ox, oy, oz, s, k, e = self._frame
            points = [((x * k + z * s) * e + ox, y * e + oy, (z * k - x * s) * e + oz)
                      for x, y, z in points]
            nx, nz = nx * k + nz * s, nz * k - nx * s

        tinte = (color[0] / 255.0, color[1] / 255.0, color[2] / 255.0, alpha)
        normal = (nx, ny, nz)
        p0 = points[0]
        for i in range(1, len(points) - 1):
            self.vertices.extend(p0)
            self.vertices.extend(points[i])
            self.vertices.extend(points[i + 1])
            self.normals.extend(normal * 3)
            self.colors.extend(tinte * 3)

    def flat(self, points, y, color, alpha=1.0) -> None:
        """Polígono convexo en el suelo. `points` son pares (x, z)."""
        self.face([(x, y, z) for x, z in points], color,
                  inside=(points[0][0], y - 1.0, points[0][1]), alpha=alpha)

    # ------------------------------------------------------------------
    # Cuerpos
    # ------------------------------------------------------------------
    def box(self, x, y, z, w, h, d, color, top=None, bottom=False) -> None:
        """Caja apoyada en `y`, centrada en (x, z)."""
        x0, x1, z0, z1, y1 = x - w / 2, x + w / 2, z - d / 2, z + d / 2, y + h
        dentro = (x, y + h / 2, z)
        for cara in (((x0, y, z0), (x1, y, z0), (x1, y1, z0), (x0, y1, z0)),
                     ((x0, y, z1), (x1, y, z1), (x1, y1, z1), (x0, y1, z1)),
                     ((x0, y, z0), (x0, y, z1), (x0, y1, z1), (x0, y1, z0)),
                     ((x1, y, z0), (x1, y, z1), (x1, y1, z1), (x1, y1, z0))):
            self.face(cara, color, dentro)
        self.face(((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)),
                  top or color, dentro)
        if bottom:
            self.face(((x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)), color, dentro)

    def prism(self, x, z, y0, y1, r0, r1, sides, color, top=None, turn=0.0,
              tilt=(0.0, 0.0)) -> None:
        """Tronco de cono: poste, tronco de árbol, cono (r1 = 0) o torre."""
        paso = math.tau / sides
        abajo = [(x + r0 * math.cos(i * paso + turn), y0, z + r0 * math.sin(i * paso + turn))
                 for i in range(sides)]
        arriba = [(x + tilt[0] + r1 * math.cos(i * paso + turn), y1,
                   z + tilt[1] + r1 * math.sin(i * paso + turn)) for i in range(sides)]
        dentro = (x + tilt[0] / 2, (y0 + y1) / 2, z + tilt[1] / 2)
        for i in range(sides):
            j = (i + 1) % sides
            if r1 > 1e-6:
                self.face((abajo[i], abajo[j], arriba[j], arriba[i]), color, dentro)
            else:
                self.face((abajo[i], abajo[j], arriba[i]), color, dentro)
        if r1 > 1e-6:
            self.face(arriba, top or color, dentro)

    def tube(self, x, y, z, length, radius, sides, color, cap=None, axis="z") -> None:
        """Cilindro acostado: ruedas (axis='x') y tanques (axis='z')."""
        def punto(i, lado):
            a = i * math.tau / sides
            p, q = radius * math.cos(a), radius * math.sin(a)
            medio = lado * length / 2
            return (x + medio, y + q, z + p) if axis == "x" else (x + p, y + q, z + medio)

        dentro = (x, y, z)
        for i in range(sides):
            self.face((punto(i, -1), punto(i + 1, -1), punto(i + 1, 1), punto(i, 1)),
                      color, dentro)
        for lado in (-1, 1):
            self.face([punto(i, lado) for i in range(sides)], cap or color, dentro)

    def blob(self, x, y, z, rx, ry, rz, color, rng=None, rough=0.14, tint=0.05) -> None:
        """Bola de veinte caras, un poco irregular: copas, matas, nubes y piedras."""
        puntos = []
        for vx, vy, vz in _ICO_V:
            k = 1.0 + (rng.uniform(-rough, rough) if rng else 0.0)
            puntos.append((x + vx * rx * k, y + vy * ry * k, z + vz * rz * k))
        dentro = (x, y, z)
        for a, b, c in _ICO_F:
            t = 1.0 + (rng.uniform(-tint, tint) if rng else 0.0)
            self.face((puntos[a], puntos[b], puntos[c]),
                      (color[0] * t, color[1] * t, color[2] * t), dentro)

    # ------------------------------------------------------------------
    # Tejados
    # ------------------------------------------------------------------
    def hip_roof(self, x, y, z, w, d, h, color, eave=0.8) -> None:
        """Tejado a cuatro aguas."""
        a, b = w / 2 + eave, d / 2 + eave
        if a >= b:
            c1, c2 = (x - (a - b * 0.8), y + h, z), (x + (a - b * 0.8), y + h, z)
        else:
            c1, c2 = (x, y + h, z - (b - a * 0.8)), (x, y + h, z + (b - a * 0.8))
        p = [(x - a, y, z - b), (x + a, y, z - b), (x + a, y, z + b), (x - a, y, z + b)]
        dentro = (x, y + h * 0.2, z)
        claro = tuple(v * 1.06 for v in color)
        if a >= b:
            self.face((p[0], p[1], c2, c1), color, dentro)
            self.face((p[3], p[2], c2, c1), color, dentro)
            self.face((p[0], p[3], c1), claro, dentro)
            self.face((p[1], p[2], c2), claro, dentro)
        else:
            self.face((p[0], p[3], c2, c1), color, dentro)
            self.face((p[1], p[2], c2, c1), color, dentro)
            self.face((p[0], p[1], c1), claro, dentro)
            self.face((p[3], p[2], c2), claro, dentro)
        # Alero: el canto que se ve desde abajo.
        self.face(p, tuple(v * 0.55 for v in color), dentro)

    def gable_roof(self, x, y, z, w, d, h, color, wall, eave=0.7) -> None:
        """Tejado a dos aguas con la cumbrera a lo largo de Z."""
        a, b = w / 2 + eave, d / 2 + eave
        c1, c2 = (x, y + h, z - b), (x, y + h, z + b)
        p = [(x - a, y, z - b), (x + a, y, z - b), (x + a, y, z + b), (x - a, y, z + b)]
        dentro = (x, y + h * 0.2, z)
        self.face((p[0], p[3], c2, c1), color, dentro)
        self.face((p[1], p[2], c2, c1), tuple(v * 1.05 for v in color), dentro)
        self.face(p, tuple(v * 0.55 for v in color), dentro)
        for lado in (-1, 1):
            zz = z + lado * d / 2
            self.face(((x - w / 2, y, zz), (x + w / 2, y, zz),
                       (x, y + h * (w / 2) / a, zz)), wall, dentro)

    # ------------------------------------------------------------------
    # Pegar cosas en una pared
    # ------------------------------------------------------------------
    def on_wall(self, side, half, u, y, w, h, color, out=0.06) -> None:
        """
        Rectángulo pegado a una pared: puertas, ventanas y zócalos.

        `side` es 'front' (+Z), 'back', 'left' o 'right'; `half` la distancia
        del centro a la pared y `u` el desplazamiento a lo largo de ella.
        """
        k = half + out
        a, b, y1 = u - w / 2, u + w / 2, y + h
        if side == "front":
            q, dentro = ((a, y, k), (b, y, k), (b, y1, k), (a, y1, k)), (u, y, 0)
        elif side == "back":
            q, dentro = ((a, y, -k), (b, y, -k), (b, y1, -k), (a, y1, -k)), (u, y, 0)
        elif side == "right":
            q, dentro = ((k, y, a), (k, y, b), (k, y1, b), (k, y1, a)), (0, y, u)
        else:
            q, dentro = ((-k, y, a), (-k, y, b), (-k, y1, b), (-k, y1, a)), (0, y, u)
        self.face(q, color, dentro)

    # ------------------------------------------------------------------
    def build(self, parent=None, name="mesh", **kwargs) -> Entity:
        """La malla lista, en un solo `Entity`."""
        kwargs.setdefault("shader", air_shader)
        return Entity(parent=parent, name=name,
                      model=Mesh(vertices=self.vertices, normals=self.normals,
                                 colors=self.colors, mode="triangle"),
                      **kwargs)
