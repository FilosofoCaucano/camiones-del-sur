"""
Vista 3D del camión
===================
Esta clase **no decide nada**: solo copia lo que dice `TruckPhysics` y lo
dibuja. Toda la conducción vive en domain/truck_physics.py, que es lógica
pura y testeable.

Es una tractomula de trompa larga con remolque articulado. Cosas que conviene
saber antes de tocarla:

  - En ursina `forward` es +Z: la trompa va en Z POSITIVO y el remolque en
    negativo. El código original lo tenía al revés y el camión rodaba de culo.
  - Cada rueda es un pivote que gira sobre su eje X con la llanta dentro. Así
    el rin rueda con la cubierta en vez de quedarse quieto.
  - Las medidas caben en los círculos de choque de domain/collision.py: si
    alargas el camión, alarga también aquellos.
"""
from __future__ import annotations

import math

from ursina import Entity, Text, Vec3, color

from core.mathutils import angle_diff
from domain.truck_physics import TruckPhysics
from ui import theme
from world import palette as P
from world.mesh import MeshBuilder
from world.shader import SUN, flat_shader

ROAD_Y = 0.12            # el asfalto está un poco por encima del pasto
WHEEL = 0.75             # radio de las ruedas


class TruckView(Entity):
    def __init__(self, physics: TruckPhysics, **kwargs):
        super().__init__(**kwargs)
        self.physics = physics

        self._wheels: list[Entity] = []
        self._wheel_spin = 0.0

        self.tractor = Entity(parent=self, name="tractor")
        self.trailer = Entity(parent=self, name="trailer")
        self._trailer_heading = physics.heading

        self._build_tractor()
        self._build_trailer()
        self._build_shadow()
        self.sync()

    # ------------------------------------------------------------------
    def _build_tractor(self) -> None:
        m = MeshBuilder()
        azul, oscuro = P.BLUE, P.shade(P.BLUE, 0.72)

        # Chasis, estribos y quinta rueda
        m.box(0, 0.62, 1.7, 1.1, 0.36, 5.6, P.INK, bottom=True)
        m.box(0, 1.02, -0.1, 1.7, 0.18, 1.7, P.STEEL, bottom=True)
        for x in (-1.02, 1.02):
            m.box(x, 0.48, 1.55, 0.42, 0.18, 1.7, P.CHROME, bottom=True)

        # Cabina con camarote
        m.box(0, 1.0, 1.55, 2.30, 2.55, 2.30, azul, bottom=True)
        m.box(0, 3.55, 1.40, 2.14, 0.46, 1.90, oscuro)
        m.face(((-1.07, 3.55, 2.70), (1.07, 3.55, 2.70), (1.07, 4.01, 2.35), (-1.07, 4.01, 2.35)),
               P.shade(azul, 1.2), (0, 3.6, 1.5))
        # Franja dorada que sube por el camarote
        for lado in ("left", "right"):
            m.push(0, 0, 1.55)
            m.on_wall(lado, 1.15, 0, 1.35, 2.30, 0.30, P.GOLD, out=0.03)
            m.on_wall(lado, 1.15, 0, 1.72, 2.30, 0.10, P.BONE, out=0.03)
            m.on_wall(lado, 1.15, 0.42, 2.25, 1.02, 0.96, P.INK, out=0.03)
            m.on_wall(lado, 1.15, 0.42, 2.32, 0.88, 0.82, P.GLASS_LIGHT, out=0.05)
            m.on_wall(lado, 1.15, 0.10, 1.98, 0.30, 0.09, P.CHROME, out=0.05)
            m.pop()
        # Parabrisas partido y visera
        m.push(0, 0, 1.55)
        m.on_wall("front", 1.15, 0, 2.42, 2.14, 0.94, P.INK, out=0.03)
        for u in (-0.52, 0.52):
            m.on_wall("front", 1.15, u, 2.48, 0.96, 0.82, P.GLASS_LIGHT, out=0.06)
        m.pop()
        m.box(0, 3.42, 2.86, 2.24, 0.12, 0.42, P.GOLD, bottom=True)
        for x in (-0.8, -0.4, 0.0, 0.4, 0.8):
            m.box(x, 4.01, 2.18, 0.18, 0.12, 0.18, (255, 176, 64))

        # Trompa
        lados = [(-0.86, 1.0), (0.86, 1.0), (0.86, 2.36), (-0.86, 2.36)]
        frente = [(-0.80, 1.0), (0.80, 1.0), (0.80, 2.10), (-0.80, 2.10)]
        dentro = (0, 1.6, 3.6)
        for i in range(4):
            j = (i + 1) % 4
            tono = P.shade(azul, 1.12) if i == 2 else azul
            m.face(((lados[i][0], lados[i][1], 2.70), (lados[j][0], lados[j][1], 2.70),
                    (frente[j][0], frente[j][1], 4.42), (frente[i][0], frente[i][1], 4.42)),
                   tono, dentro)
        m.face([(x, y, 4.42) for x, y in frente], oscuro, dentro)
        m.push(0, 0, 0)
        # Persiana cromada
        m.on_wall("front", 4.42, 0, 1.06, 1.34, 0.98, P.CHROME, out=0.04)
        for i in range(5):
            m.on_wall("front", 4.42, -0.48 + i * 0.24, 1.14, 0.12, 0.82, P.INK, out=0.07)
        m.pop()
        m.box(0, 2.10, 4.30, 0.12, 0.20, 0.12, P.GOLD)

        # Guardabarros, farolas y defensa
        for lado in (-1, 1):
            x = lado * 1.02
            m.box(x, 1.52, 3.55, 0.50, 0.16, 1.70, oscuro, bottom=True)
            m.box(x, 1.02, 4.34, 0.50, 0.50, 0.14, oscuro)
            m.box(x, 1.10, 4.40, 0.36, 0.34, 0.12, (255, 246, 206))
            m.box(x, 1.02, 2.70, 0.50, 0.50, 0.14, oscuro)
            # Tanque de combustible
            m.tube(x, 0.92, 1.55, 1.55, 0.36, 10, P.CHROME, P.STEEL)
            # Exosto
            m.prism(lado * 1.02, 0.28, 1.05, 4.55, 0.11, 0.11, 7, P.CHROME)
            m.prism(lado * 1.02, 0.28, 2.10, 3.40, 0.17, 0.17, 7, P.STEEL)
            # Espejo
            m.box(lado * 1.36, 2.45, 2.72, 0.10, 0.72, 0.26, P.CHROME, bottom=True)
            m.box(lado * 1.24, 2.80, 2.72, 0.22, 0.06, 0.06, P.STEEL, bottom=True)
            # Guardabarros traseros
            m.box(lado * 1.10, 1.56, 0.05, 0.56, 0.07, 1.9, P.INK, bottom=True)
        m.box(0, 0.42, 4.48, 2.44, 0.52, 0.26, P.CHROME, bottom=True)
        m.box(0, 0.54, 4.62, 0.90, 0.24, 0.04, P.GOLD)

        m.build(self.tractor, "tractor_body")

        self._add_wheel(self.tractor, -1.05, 3.55)
        self._add_wheel(self.tractor, 1.05, 3.55)
        for z in (0.78, -0.72):
            self._add_wheel(self.tractor, -1.08, z, ancho=0.62)
            self._add_wheel(self.tractor, 1.08, z, ancho=0.62)

    # ------------------------------------------------------------------
    def _build_trailer(self) -> None:
        """El remolque va detrás del tractor, o sea en Z negativo."""
        m = MeshBuilder()
        cz, largo, w, y0, alto = -4.25, 9.0, 2.5, 1.42, 3.05
        hueso = P.BONE

        m.box(0, y0, cz, w, alto, largo, hueso, top=(252, 249, 240), bottom=True)
        # Marco
        for y in (y0, y0 + alto - 0.16):
            for lado, half, u in (("left", w / 2, largo), ("right", w / 2, largo),
                                  ("back", largo / 2, w), ("front", largo / 2, w)):
                m.push(0, 0, cz)
                m.on_wall(lado, half, 0, y, u, 0.16, P.CHROME, out=0.03)
                m.pop()

        # Cenefa de rombos, como en las chivas
        tonos = [P.RED_TILE, P.GOLD, P.BLUE, P.TEAL]
        n, y = 10, y0 + 0.62
        paso = (largo - 0.3) / n
        for lado in (-1, 1):
            x = lado * (w / 2 + 0.05)
            fuera = (0, y, cz)
            m.face(((x - lado * 0.02, y - 0.44, cz - largo / 2 + 0.1),
                    (x - lado * 0.02, y - 0.44, cz + largo / 2 - 0.1),
                    (x - lado * 0.02, y + 0.44, cz + largo / 2 - 0.1),
                    (x - lado * 0.02, y + 0.44, cz - largo / 2 + 0.1)), P.NIGHT, fuera)
            for i in range(n):
                zc = cz - largo / 2 + 0.15 + (i + 0.5) * paso
                for r, xx, tono in ((0.36, x, tonos[i % 4]),
                                    (0.17, x + lado * 0.02, P.BONE)):
                    m.face(((xx, y - r, zc), (xx, y, zc + r * 1.12), (xx, y + r, zc),
                            (xx, y, zc - r * 1.12)), tono, fuera)

        # Puertas traseras
        zb = cz - largo / 2
        m.push(0, 0, cz)
        for u in (-0.60, 0.60):
            m.on_wall("back", largo / 2, u, y0 + 0.22, 1.12, alto - 0.44, (232, 226, 210), out=0.04)
            for v in (-0.30, 0.30):
                m.on_wall("back", largo / 2, u + v, y0 + 0.26, 0.07, alto - 0.52, P.STEEL, out=0.08)
        m.pop()
        # Chasis, faldón con cinta reflectiva y luces
        m.box(0, 1.08, cz, 1.2, 0.34, largo - 0.3, P.INK, bottom=True)
        m.box(0, 0.62, zb + 0.10, 2.36, 0.30, 0.14, P.INK, bottom=True)
        for i in range(8):
            m.box(-1.03 + i * 0.294, 0.68, zb + 0.01, 0.29, 0.18, 0.04,
                  (214, 52, 40) if i % 2 else P.LINE_WHITE, bottom=True)
        for x in (-1.0, 1.0):
            m.box(x, 1.08, zb - 0.02, 0.44, 0.28, 0.08, (214, 40, 34), bottom=True)
            m.box(x, y0 + alto - 0.42, zb - 0.04, 0.22, 0.12, 0.06, (255, 96, 60), bottom=True)
        # Patas de apoyo y cajón de herramientas
        for x in (-0.8, 0.8):
            m.box(x, 0.45, -1.95, 0.16, 1.0, 0.16, P.STEEL)
        m.box(0, 0.72, -3.3, 2.3, 0.62, 1.1, P.STEEL, bottom=True)
        m.build(self.trailer, "trailer_body")

        # Franja del color de la carga: se ve qué llevas sin mirar el tablero.
        c = MeshBuilder()
        for lado in ("left", "right"):
            c.push(0, 0, cz)
            c.on_wall(lado, w / 2, 0, y0 + alto - 0.52, largo - 0.2, 0.30, (255, 255, 255), out=0.045)
            c.pop()
        c.push(0, 0, cz)
        c.on_wall("back", largo / 2, 0, y0 + alto - 0.52, w - 0.2, 0.22, (255, 255, 255), out=0.09)
        c.pop()
        self.cargo_stripe = c.build(self.trailer, "cargo_stripe")
        self.set_cargo(None)

        for lado in (-1, 1):
            Text(parent=self.trailer, text="Camiones del Sur", font=theme.TITLE, origin=(0, 0),
                 position=(lado * (w / 2 + 0.07), y0 + 1.78, cz), rotation_y=-90 * lado,
                 scale=29, color=theme.NIGHT)

        for z in (-5.9, -7.5):
            self._add_wheel(self.trailer, -1.08, z, ancho=0.62)
            self._add_wheel(self.trailer, 1.08, z, ancho=0.62)

    def set_cargo(self, tint) -> None:
        """Color de la carga (0-1) o `None` si va vacío."""
        self.cargo_stripe.color = (color.rgb(*tint) if tint is not None
                                   else color.rgb32(*P.CHROME))

    # ------------------------------------------------------------------
    def _add_wheel(self, parent: Entity, x: float, z: float, ancho: float = 0.44) -> None:
        pivot = Entity(parent=parent, position=(x, WHEEL, z))
        m = MeshBuilder()
        m.tube(0, 0, 0, ancho, WHEEL, 12, P.RUBBER, P.shade(P.RUBBER, 1.3), axis="x")
        m.tube(0, 0, 0, ancho + 0.05, WHEEL * 0.56, 8, P.CHROME, P.CHROME, axis="x")
        m.tube(0, 0, 0, ancho + 0.14, WHEEL * 0.22, 6, P.GOLD, P.GOLD, axis="x")
        m.build(pivot, "wheel")
        self._wheels.append(pivot)

    def _build_shadow(self) -> None:
        """Mancha en el suelo. Se corre hacia el lado contrario al sol."""
        self._shadows = []
        for parent, z0, z1, alto in ((self.tractor, -0.6, 4.6, 2.6), (self.trailer, -8.8, 0.3, 3.4)):
            m = MeshBuilder()
            a = 1.35
            m.flat(((-a, z0), (a, z0), (a, z1), (-a, z1)), 0.0, (18, 34, 74), alpha=0.30)
            e = m.build(parent, "truck_shadow", shader=flat_shader)
            e.setDepthWrite(False)
            e.setDepthOffset(3)
            self._shadows.append((e, alto))

    # ------------------------------------------------------------------
    def sync(self, dt: float = 0.0) -> None:
        """Copia la física a la escena. Se llama una vez por frame."""
        p = self.physics
        self.position = Vec3(p.x, ROAD_Y, p.z)
        self.rotation_y = p.heading

        # El remolque persigue al tractor con retraso: da la sensación de
        # articulado sin necesidad de simular física de dos cuerpos.
        if dt > 0.0:
            diff = angle_diff(self._trailer_heading, p.heading)
            follow = 3.5 if abs(p.speed) > 1.0 else 8.0
            self._trailer_heading += diff * min(1.0, follow * dt)
            self.trailer.rotation_y = angle_diff(p.heading, self._trailer_heading)

            # Rodadura: sobre el eje X del pivote, que es el correcto.
            self._wheel_spin += math.degrees(p.speed * dt / WHEEL)
            self._wheel_spin %= 360.0
            for pivot in self._wheels:
                pivot.rotation_x = self._wheel_spin

        # La sombra apunta siempre al mismo lado del mundo, no del camión.
        kx, kz = -SUN[0] / SUN[1], -SUN[2] / SUN[1]
        for (sombra, alto), rumbo in zip(self._shadows, (p.heading, self._trailer_heading)):
            rad = math.radians(rumbo)
            s, c = math.sin(rad), math.cos(rad)
            k = alto * 0.42
            sombra.position = Vec3((kx * c - kz * s) * k, 0.20, (kx * s + kz * c) * k)
