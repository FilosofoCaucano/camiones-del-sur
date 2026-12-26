"""
Árboles, cultivos y montañas
============================
Los árboles van donde dice el trazado común, porque chocan. Lo demás (matas,
piedras, surcos de cultivo) es adorno: se puede pasar por encima.
"""
from __future__ import annotations

import math

from world import palette as P
from world.mesh import MeshBuilder


# ----------------------------------------------------------------------
# Árboles
# ----------------------------------------------------------------------
def kind_of_tree(tree, rng) -> str:
    """En la costa hay palmas; en tierra fría, pinos; y de vez en cuando, uno en flor."""
    r = rng.random()
    if tree.z < -190:
        return "palm" if r < 0.62 else "leafy"
    if r < 0.07:
        return "yellow"
    if r < 0.13:
        return "pink"
    if r < 0.30:
        return "pine"
    return "leafy"


def tree_shadow_radius(kind: str, tree) -> float:
    return {"palm": tree.width * 2.3, "pine": tree.width * 1.7}.get(kind, tree.width * 2.4)


def draw_tree(m: MeshBuilder, tree, kind: str, rng) -> None:
    x, z, h, w = tree.x, tree.z, tree.height, tree.width
    r = tree.trunk_radius
    bark = (120, 82, 52)

    if kind == "palm":
        alto = h * 1.45
        dx, dz = rng.uniform(-0.9, 0.9), rng.uniform(-0.9, 0.9)
        m.prism(x, z, 0, alto, r * 0.8, r * 0.45, 5, (166, 140, 104), tilt=(dx, dz))
        cx, cz = x + dx, z + dz
        hojas = 8
        for i in range(hojas):
            a = i * math.tau / hojas + rng.uniform(-0.15, 0.15)
            c, s = math.cos(a), math.sin(a)
            largo = w * 2.9
            verde = P.shade((74, 142, 66), rng.uniform(0.88, 1.14))
            base = (cx, alto, cz)
            codo = (cx + c * largo * 0.55, alto + 0.55, cz + s * largo * 0.55)
            punta = (cx + c * largo, alto - 1.5, cz + s * largo)
            ala = 0.55 * w
            izq = (codo[0] - s * ala, codo[1] - 0.45, codo[2] + c * ala)
            der = (codo[0] + s * ala, codo[1] - 0.45, codo[2] - c * ala)
            abajo = (codo[0], codo[1] - 5, codo[2])
            for cara in ((base, codo, izq), (base, codo, der),
                         (codo, punta, izq), (codo, punta, der)):
                m.face(cara, verde, abajo)
                m.face(cara, P.shade(verde, 0.62), (codo[0], codo[1] + 5, codo[2]))
        m.blob(cx, alto - 0.35, cz, 0.5, 0.42, 0.5, (150, 98, 46), rng)
        return

    if kind == "pine":
        m.prism(x, z, 0, h * 0.35, r, r * 0.8, 5, bark)
        verde = P.shade((46, 108, 72), rng.uniform(0.9, 1.15))
        for i, (y0, y1, ancho) in enumerate(((0.20, 0.66, 1.75), (0.46, 0.90, 1.40),
                                             (0.72, 1.18, 1.02))):
            m.prism(x, z, h * y0, h * y1, w * ancho, 0.0, 7,
                    P.shade(verde, 1.0 + i * 0.07), turn=rng.uniform(0, 1))
        return

    copa = {"yellow": (244, 196, 52), "pink": (226, 138, 176)}.get(
        kind, P.mix(tree.green, (120, 170, 70), 0.42))
    m.prism(x, z, 0, h * 0.62, r, r * 0.62, 5, bark)
    m.blob(x, h * 0.82, z, w * 2.1, w * 1.75, w * 2.1, copa, rng, tint=0.08)
    a = rng.uniform(0, math.tau)
    m.blob(x + math.cos(a) * w * 1.25, h * 0.66, z + math.sin(a) * w * 1.25,
           w * 1.35, w * 1.10, w * 1.35, P.shade(copa, 0.92), rng, tint=0.08)
    a += rng.uniform(1.8, 2.8)
    m.blob(x + math.cos(a) * w * 1.05, h * 0.95, z + math.sin(a) * w * 1.05,
           w * 1.15, w * 0.95, w * 1.15, P.shade(copa, 1.07), rng, tint=0.08)


# ----------------------------------------------------------------------
# Cultivos y adornos del suelo
# ----------------------------------------------------------------------
CROPS = [
    # nombre, color de la mata, color del detalle, alto
    ("café", (52, 104, 56), (206, 62, 48), 1.35),
    ("caña", (158, 188, 78), None, 2.1),
    ("flores", (86, 138, 74), (226, 92, 150), 0.62),
    ("flores", (92, 142, 70), (246, 200, 70), 0.62),
    ("flores", (84, 134, 80), (158, 112, 210), 0.62),
    ("papa", (88, 136, 70), (236, 232, 240), 0.70),
    ("lulo", (104, 150, 82), (240, 150, 50), 1.10),
]


def draw_crop(m: MeshBuilder, x, z, w, d, heading, crop, rng) -> None:
    """Un lote con sus surcos. Se puede pasar por encima, así que no lleva sombra."""
    nombre, color, detail, h = crop
    m.push(x, 0, z, heading=heading)
    tierra = P.shade((150, 112, 74), rng.uniform(0.92, 1.08))
    m.flat(((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)), 0.05, tierra)
    surcos = max(4, int(w / 3.6))
    tramos = max(4, int(d / 3.6))
    for i in range(surcos):
        u = (i + 0.5) / surcos * w - w / 2
        for j in range(tramos):
            v0, v1 = j / tramos * d - d / 2, (j + 1) / tramos * d - d / 2
            t = P.shade(color, rng.uniform(0.86, 1.14))
            alto, ancho = h * rng.uniform(0.72, 1.2), rng.uniform(0.85, 1.15)
            c0, c1 = (u, alto, v0 + 0.9), (u, alto, v1 - 0.9)
            dentro = (u, 0.05, (v0 + v1) / 2)
            m.face(((u - ancho, 0.06, v0), (u - ancho, 0.06, v1), c1, c0), t, dentro)
            m.face(((u + ancho, 0.06, v0), (u + ancho, 0.06, v1), c1, c0), t, dentro)
            m.face(((u - ancho, 0.06, v0), (u + ancho, 0.06, v0), c0), t, dentro)
            m.face(((u - ancho, 0.06, v1), (u + ancho, 0.06, v1), c1), t, dentro)
            if nombre == "flores":
                for q in (v0 + 0.9, (v0 + v1) / 2, v1 - 0.9):
                    m.prism(u + rng.uniform(-0.25, 0.25), q, alto * 0.82, alto + 0.42,
                            0.16, rng.uniform(0.42, 0.60), 5,
                            P.shade(detail, rng.uniform(0.9, 1.12)), turn=rng.uniform(0, 1))
            elif detail and rng.random() < 0.45:
                q = rng.uniform(v0 + 0.8, v1 - 0.8)
                m.box(u + rng.uniform(-0.3, 0.3), alto * 0.72, q, 0.42, 0.42, 0.42, detail)
    m.pop()


def draw_bush(m: MeshBuilder, x, z, rng) -> None:
    r = rng.uniform(0.5, 1.15)
    m.blob(x, r * 0.32, z, r, r * 0.75, r,
           P.shade(rng.choice(P.GRASS), rng.uniform(0.72, 0.95)), rng, rough=0.2)


def draw_stone(m: MeshBuilder, x, z, rng) -> None:
    r = rng.uniform(0.35, 0.9)
    m.blob(x, r * 0.2, z, r * 1.2, r * 0.7, r, P.shade(P.ROCK, rng.uniform(0.85, 1.12)),
           rng, rough=0.22)


def draw_flowers(m: MeshBuilder, x, z, rng) -> None:
    c = rng.choice([(246, 214, 92), (236, 110, 128), (250, 246, 236), (170, 120, 214)])
    for _ in range(rng.randint(3, 6)):
        a, b = x + rng.uniform(-1.8, 1.8), z + rng.uniform(-1.8, 1.8)
        m.prism(a, b, 0.0, 0.55, 0.05, 0.05, 3, (84, 136, 60))
        m.prism(a, b, 0.45, 0.78, 0.12, 0.30, 5, c)


# ----------------------------------------------------------------------
# Horizonte
# ----------------------------------------------------------------------
def _on_square(t: float, half: float) -> tuple[float, float]:
    """Punto del borde de un cuadrado de semilado `half`; t de 0 a 4 da la vuelta."""
    lado, f = int(t) % 4, t - int(t)
    k = -half + 2 * half * f
    return [(k, half), (half, -k), (-k, -half), (-half, k)][lado]


def draw_mountains(m: MeshBuilder, bounds: float, rng, sea: str = "north") -> None:
    """
    Cordilleras alrededor del mapa, menos del lado del mar.

    Son anillos cuadrados cada vez más altos: lomas verdes, monte y, al fondo,
    picos azules con nieve.
    """
    pasos = 112
    anillos = [(4, 0.0, 0.0), (34, 5, 9), (84, 14, 30), (150, 30, 62), (240, 52, 112),
               (360, 74, 210), (520, 30, 120), (760, 0, 30)]
    fases = [rng.uniform(0, math.tau) for _ in range(6)]

    def perfil(t):
        v = (math.sin(t * 2.7 + fases[0]) + math.sin(t * 5.9 + fases[1]) * 0.6
             + math.sin(t * 11.3 + fases[2]) * 0.35)
        return 0.5 + 0.5 * v / 1.95

    def costa(t):
        """0 en el tramo del mar y 1 en el resto, con paso suave."""
        # El lado norte (Z negativo) es t entre 2 y 3; el occidente (X negativo), entre 3 y 4.
        d = (t - (2.0 if sea == "north" else 3.0)) % 4.0
        return 0.0 if d <= 1.0 else min(1.0, min(d - 1.0, 4.0 - d) / 0.22)

    filas = []
    for salto, bajo, alto in anillos:
        fila = []
        for i in range(pasos):
            t = i * 4.0 / pasos
            q = t + (rng.uniform(-0.3, 0.3) * 4.0 / pasos if salto > 10 else 0.0)
            x, z = _on_square(q % 4.0, bounds + salto + (rng.uniform(-0.10, 0.10) * salto))
            y = (bajo + (alto - bajo) * perfil(t) * rng.uniform(0.72, 1.18)) * costa(t)
            fila.append((x, y if salto > 10 else 0.0, z))
        filas.append(fila)

    for k in range(len(filas) - 1):
        for i in range(pasos):
            j = (i + 1) % pasos
            t = i * 4.0 / pasos
            if costa(t) == 0.0 and costa((i + 1) * 4.0 / pasos % 4.0) == 0.0:
                continue
            a, b, c, d = filas[k][i], filas[k][j], filas[k + 1][j], filas[k + 1][i]
            for tri in ((a, b, c), (a, c, d)):
                y = sum(p[1] for p in tri) / 3
                if y > 158:
                    color = P.mix(P.SNOW, P.MOUNTAIN, 0.22)
                elif y > 62:
                    color = P.mix(P.MOUNTAIN, (118, 146, 168), min(1.0, (y - 62) / 66))
                elif y > 24:
                    color = P.mix(P.HILLS[1], P.MOUNTAIN, (y - 24) / 38)
                else:
                    color = P.mix(P.HILLS[0], P.HILLS[1], y / 24)
                abajo = (sum(p[0] for p in tri) / 3, y - 400, sum(p[2] for p in tri) / 3)
                m.face(tri, P.shade(color, rng.uniform(0.93, 1.07)), abajo)


def draw_sea(m: MeshBuilder, bounds: float, rng, sea: str = "north") -> None:
    """Playa y mar, más allá del límite: el Caribe al norte o el Pacífico al occidente."""
    def flat(puntos, y, color):
        m.flat(puntos if sea == "north" else [(z, -x) for x, z in puntos], y, color)

    n, ancho = 26, bounds * 2.7
    orilla = [(-ancho + 2 * ancho * i / n, -(bounds + 46 + 12 * math.sin(i * 0.9)
                                            + rng.uniform(-6, 6))) for i in range(n + 1)]
    for i in range(n):
        (x0, z0), (x1, z1) = orilla[i], orilla[i + 1]
        flat(((x0, -bounds + 2), (x1, -bounds + 2), (x1, z1), (x0, z0)), -0.04,
               P.shade(P.SAND, rng.uniform(0.96, 1.04)))
        flat(((x0, z0 + 3), (x1, z1 + 3), (x1, z1 - 3), (x0, z0 - 3)), -0.02, (246, 250, 246))
        for k, (a, b) in enumerate(((0, 60), (60, 200), (200, 520), (520, 1500))):
            c = P.mix((94, 196, 200), P.SEA, min(1.0, k / 2.0))
            flat(((x0, z0 - a), (x1, z1 - a), (x1, z1 - b), (x0, z0 - b)), -0.03,
                   P.shade(c, rng.uniform(0.95, 1.05)))


def draw_sky(m: MeshBuilder, radius: float) -> None:
    """Media esfera con degradado: hueso en el horizonte y azul arriba."""
    lados = 28
    niveles = [(-0.10, P.HORIZON), (0.02, P.HORIZON), (0.10, P.mix(P.HORIZON, P.SKY_MID, 0.45)),
               (0.24, P.SKY_MID), (0.52, P.mix(P.SKY_MID, P.SKY_TOP, 0.6)), (1.0, P.SKY_TOP)]
    for k in range(len(niveles) - 1):
        (e0, c0), (e1, c1) = niveles[k], niveles[k + 1]
        for i in range(lados):
            a0, a1 = i * math.tau / lados, (i + 1) * math.tau / lados
            r0, r1 = math.sqrt(max(0, 1 - e0 * e0)), math.sqrt(max(0, 1 - e1 * e1))
            q = [(r0 * math.cos(a0), e0, r0 * math.sin(a0), c0),
                 (r0 * math.cos(a1), e0, r0 * math.sin(a1), c0),
                 (r1 * math.cos(a1), e1, r1 * math.sin(a1), c1),
                 (r1 * math.cos(a0), e1, r1 * math.sin(a0), c1)]
            for tri in ((0, 1, 2), (0, 2, 3)):
                # Se ve desde dentro, y con el color por vértice sale el degradado.
                for n in tri:
                    x, y, z, c = q[n]
                    m.vertices.extend((x * radius, y * radius, z * radius))
                    m.normals.extend((0.0, 1.0, 0.0))
                    m.colors.extend((c[0] / 255, c[1] / 255, c[2] / 255, 1.0))


def draw_clouds(m: MeshBuilder, rng, count=16, reach=1250.0) -> None:
    for _ in range(count):
        a = rng.uniform(0, math.tau)
        r = rng.uniform(0.35, 1.0) * reach
        x, z, y = math.cos(a) * r, math.sin(a) * r, rng.uniform(170, 300)
        k = rng.uniform(16, 34)
        for i in range(rng.randint(3, 5)):
            u = (i - 1.6) * k * 0.95
            m.blob(x + u, y + rng.uniform(-2, 3), z + rng.uniform(-0.4, 0.4) * k,
                   k * rng.uniform(0.75, 1.15), k * rng.uniform(0.34, 0.5), k * rng.uniform(0.6, 0.9),
                   P.CLOUD, rng, rough=0.1, tint=0.02)
