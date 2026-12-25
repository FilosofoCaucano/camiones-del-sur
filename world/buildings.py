"""
Casas, iglesias y edificios
===========================
Se dibujan dentro de la huella que marca `domain/layout.py`, que es la misma
que usan las colisiones. Cada pieza se construye mirando a +Z y quien llama la
gira hacia la plaza.
"""
from __future__ import annotations

from world import palette as P
from world.mesh import MeshBuilder

FLOOR = 4.4          # alto de un piso


def _window(m: MeshBuilder, side, half, u, y, color, w=1.5, h=1.9) -> None:
    """Marco de color, vidrio y un reflejo."""
    m.on_wall(side, half, u, y, w + 0.5, h + 0.5, color, out=0.05)
    m.on_wall(side, half, u, y + 0.25, w, h, P.GLASS, out=0.10)
    m.on_wall(side, half, u - w * 0.22, y + 0.25 + h * 0.5, w * 0.36, h * 0.42,
              P.GLASS_LIGHT, out=0.14)


def house(m: MeshBuilder, w, d, floors, accent, rng) -> None:
    """Casa de pueblo: cal, zócalo de color, teja de barro y balcón si es de dos pisos."""
    wall = rng.choice(P.WALL)
    if rng.random() < 0.35:
        wall = P.mix(wall, accent, 0.28)
    tile = rng.choice(P.TILE)
    dark = P.shade(accent, 0.82)
    h = FLOOR * floors + 0.6

    m.box(0, 0, 0, w, h, d, wall)
    for side, half, ancho in (("front", d / 2, w), ("back", d / 2, w),
                              ("left", w / 2, d), ("right", w / 2, d)):
        m.on_wall(side, half, 0, 0, ancho, 1.05, accent, out=0.04)

    # Puerta en el centro y ventanas a los lados.
    m.on_wall("front", d / 2, 0, 0, 2.5, 3.5, dark, out=0.09)
    m.on_wall("front", d / 2, 0, 0, 1.9, 3.1, P.WOOD, out=0.13)
    m.on_wall("front", d / 2, 0, 0, 0.12, 3.1, P.shade(P.WOOD, 0.6), out=0.16)
    huecos = (-w * 0.34, w * 0.34) if w > 7.5 else (-w * 0.35, w * 0.35)
    for u in huecos:
        _window(m, "front", d / 2, u, 1.5, accent)
        _window(m, "back", d / 2, u, 1.5, accent)
    for side in ("left", "right"):
        for u in (-d * 0.24, d * 0.24):
            _window(m, side, w / 2, u, 1.5, accent)

    if floors > 1:
        y = FLOOR
        for u in (-w * 0.32, 0.0, w * 0.32):
            _window(m, "front", d / 2, u, y + 0.75, accent, h=2.3)
        for side, half, largo in (("back", d / 2, w), ("left", w / 2, d), ("right", w / 2, d)):
            for u in (-largo * 0.25, largo * 0.25):
                _window(m, side, half, u, y + 1.2, accent)
        # Balcón corrido
        z = d / 2 + 0.55
        m.box(0, y + 0.05, z, w * 0.92, 0.22, 1.1, P.WOOD, bottom=True)
        m.box(0, y + 1.25, d / 2 + 1.02, w * 0.92, 0.16, 0.14, dark, bottom=True)
        pasos = max(5, int(w * 0.92 / 0.9))
        for i in range(pasos + 1):
            u = -w * 0.45 + w * 0.90 * i / pasos
            m.box(u, y + 0.25, d / 2 + 1.02, 0.12, 1.02, 0.12, dark)
        # Materas
        for u in (-w * 0.30, w * 0.05, w * 0.33):
            m.blob(u, y + 1.45, d / 2 + 1.05, 0.55, 0.36, 0.34,
                   rng.choice([(222, 72, 92), (236, 176, 60), (214, 92, 150)]), rng)

    m.hip_roof(0, h, 0, w, d, min(w, d) * 0.30 + 0.5, tile)


def church(m: MeshBuilder, w, d, accent, rng) -> None:
    """La iglesia de la plaza: dos torres, rosetón y puerta grande."""
    wall = P.mix((252, 246, 232), P.GOLD, 0.10)
    trim = P.mix((255, 252, 244), accent, 0.30)
    tile = P.TILE[0]
    tw = 3.6

    # Nave
    m.box(0, 0, -0.8, w - 1.2, 9.0, d - 1.6, wall)
    m.gable_roof(0, 9.0, -0.8, w - 1.2, d - 1.6, 3.4, tile, wall)
    for side in ("left", "right"):
        for u in (-d * 0.30, -0.6, d * 0.18):
            m.on_wall(side, (w - 1.2) / 2, u, 3.2, 1.2, 3.4, trim, out=0.05)
            m.on_wall(side, (w - 1.2) / 2, u, 3.4, 0.8, 3.0, P.GLASS, out=0.10)

    # Fachada entre las torres
    z = d / 2 - 0.9
    m.box(0, 0, z, w - 2 * tw + 0.4, 12.2, 1.5, wall)
    m.on_wall("front", z + 0.75, 0, 0, 3.4, 5.4, trim, out=0.05)
    m.on_wall("front", z + 0.75, 0, 0, 2.6, 4.8, P.WOOD, out=0.10)
    m.on_wall("front", z + 0.75, 0, 0, 0.14, 4.8, P.shade(P.WOOD, 0.6), out=0.14)
    m.on_wall("front", z + 0.75, 0, 7.4, 2.4, 2.4, trim, out=0.05)
    m.on_wall("front", z + 0.75, 0, 7.75, 1.7, 1.7, P.GLASS, out=0.10)
    m.gable_roof(0, 12.2, z, w - 2 * tw + 0.4, 1.5, 1.7, tile, wall, eave=0.25)

    # Torres
    for lado in (-1, 1):
        x = lado * (w / 2 - tw / 2)
        zt = d / 2 - tw / 2
        m.box(x, 0, zt, tw, 13.0, tw, wall)
        m.box(x, 13.0, zt, tw + 0.5, 0.5, tw + 0.5, trim, bottom=True)
        m.box(x, 13.5, zt, tw - 0.5, 3.6, tw - 0.5, wall)
        m.push(x, 0, zt)
        for side in ("front", "back", "left", "right"):
            m.on_wall(side, (tw - 0.5) / 2, 0, 14.0, 1.4, 2.5, P.NIGHT, out=0.05)
            m.on_wall(side, tw / 2, 0, 4.0, 0.9, 2.2, P.GLASS, out=0.06)
            m.on_wall(side, tw / 2, 0, 0, tw, 1.2, accent, out=0.04)
        m.pop()
        m.prism(x, zt, 17.1, 20.6, tw * 0.62, 0.0, 8, tile, turn=0.39)
        m.box(x, 20.4, zt, 0.20, 2.0, 0.20, P.GOLD)
        m.box(x, 21.4, zt, 1.0, 0.20, 0.20, P.GOLD, bottom=True)


def block(m: MeshBuilder, w, d, height, accent, rng) -> None:
    """Edificio de ciudad grande: ladrillo, ventanales por piso y local abajo."""
    wall = rng.choice(P.BRICK) if rng.random() < 0.7 else P.mix((240, 236, 226), accent, 0.12)
    floors = max(3, int(height / 3.6))
    h = floors * 3.6 + 0.8
    m.box(0, 0, 0, w, h, d, wall, top=(176, 172, 162))

    for side, half, largo in (("front", d / 2, w), ("back", d / 2, w),
                              ("left", w / 2, d), ("right", w / 2, d)):
        m.on_wall(side, half, 0, 0, largo, 3.3, accent, out=0.05)
        m.on_wall(side, half, 0, 0.5, largo * 0.82, 2.2, P.GLASS, out=0.10)
        columnas = max(2, int(largo / 3.0))
        for piso in range(1, floors):
            y = piso * 3.6 + 0.9
            m.on_wall(side, half, 0, y - 0.45, largo * 0.90, 0.28, P.shade(wall, 1.22), out=0.08)
            for i in range(columnas):
                u = (i + 0.5) / columnas * largo * 0.90 - largo * 0.45
                vidrio = P.GLASS_LIGHT if rng.random() < 0.22 else P.GLASS
                m.on_wall(side, half, u, y, largo * 0.90 / columnas - 0.7, 1.9, vidrio, out=0.07)
    # Toldo del local y remate
    m.box(0, 3.1, d / 2 + 0.7, w * 0.86, 0.22, 1.5, P.shade(accent, 1.12), bottom=True)
    m.box(0, h, 0, w + 0.3, 0.6, d + 0.3, P.shade(wall, 0.86), top=(168, 164, 154))
    m.box(w * 0.2, h + 0.6, -d * 0.15, w * 0.30, 2.0, d * 0.30, P.shade(wall, 1.1))
    m.prism(-w * 0.22, d * 0.14, h + 0.6, h + 2.8, 1.0, 1.0, 8, (228, 230, 230))


def fuel_station(m: MeshBuilder, layout_props, accent=P.RED_TILE) -> None:
    """Gasolinera, centrada en el origen. Los sólidos salen del trazado común."""
    m.box(0, 6.8, 0, 18.4, 0.9, 12.4, P.BONE, top=(236, 232, 222), bottom=True)
    for y, alto, c in ((6.75, 0.34, accent), (7.36, 0.20, P.GOLD)):
        for side, half, largo in (("front", 6.2, 18.4), ("back", 6.2, 18.4),
                                  ("left", 9.2, 12.4), ("right", 9.2, 12.4)):
            m.on_wall(side, half, 0, y, largo, alto, c, out=0.06)

    for p in layout_props:
        if p.kind == "pillar":
            m.box(p.x, 0, p.z, p.width, 6.8, p.depth, P.BONE)
            m.box(p.x, 0, p.z, p.width + 0.3, 1.1, p.depth + 0.3, accent)
        elif p.kind == "pump":
            m.box(p.x, 0, p.z, p.width + 0.5, 0.3, p.depth + 0.8, (210, 206, 196))
            m.box(p.x, 0.3, p.z, p.width, 2.1, p.depth, accent, top=P.shade(accent, 1.15))
            for lado in ("left", "right"):
                m.push(p.x, 0, p.z)
                m.on_wall(lado, p.width / 2, 0, 1.35, p.depth * 0.7, 0.7, P.BONE, out=0.05)
                m.on_wall(lado, p.width / 2, 0, 1.55, p.depth * 0.5, 0.3, P.INK, out=0.09)
                m.pop()
        elif p.kind == "shop":
            m.push(p.x, 0, p.z, heading=180)
            w, d = p.width, p.depth
            m.box(0, 0, 0, w, 4.2, d, P.WALL[0])
            m.on_wall("front", d / 2, 0, 0, w, 0.9, accent, out=0.04)
            m.on_wall("front", d / 2, -w * 0.18, 1.1, w * 0.5, 2.2, P.GLASS, out=0.08)
            m.on_wall("front", d / 2, w * 0.30, 0, 1.8, 3.1, P.GLASS_LIGHT, out=0.08)
            m.on_wall("back", d / 2, 0, 0, w, 0.9, accent, out=0.04)
            m.hip_roof(0, 4.2, 0, w, d, 1.9, P.TILE[1])
            m.pop()
