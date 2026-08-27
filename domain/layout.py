"""
Trazado del mundo
=================
Calcula DÓNDE va cada cosa: edificios, árboles y elementos de gasolinera.

Es lógica pura y determinista (con semilla fija), y existe por una razón muy
concreta: la geometría que se dibuja y la que colisiona **tienen que salir
del mismo sitio**. Si el constructor 3D coloca los árboles con un RNG y el
sistema de colisiones los recoloca con otro, acabas con paredes invisibles
donde no hay nada y edificios que se atraviesan. Ese bug es de los más
desquiciantes de encontrar.

Aquí se calcula una vez; `world/builder.py` lo dibuja y
`domain/collision.py` lo convierte en obstáculos.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from config.settings import GameConfig
from content.loader import City, Content
from core.mathutils import dist2d
from domain.roads import RoadNetwork

# Planta de una ciudad: (offset X, offset Z, altura, ancho, fondo).
# Se escala por el tamaño de cada ciudad.
#
# Los edificios forman un ANILLO y dejan la plaza central libre. La planta
# original los ponía a ±7 y ±13 del centro, es decir, justo encima de la zona
# de carga: mientras no había colisiones daba igual porque se atravesaban,
# pero en cuanto los edificios son sólidos el encargo se vuelve imposible.
PLAZA_RADIUS = 24.0          # radio despejado en el centro de cada ciudad

CITY_BLOCKS = [
    (0, -32, 24, 12, 10),
    (0, 32, 18, 12, 10),
    (-32, 0, 20, 10, 12),
    (32, 0, 15, 10, 12),
    (-26, -26, 12, 8, 8),
    (26, -26, 16, 8, 8),
    (-26, 26, 10, 8, 8),
    (26, 26, 14, 8, 8),
    (-14, -34, 9, 7, 7),
    (14, 34, 11, 7, 7),
    (-36, -18, 13, 7, 7),
    (36, 18, 12, 7, 7),
]

CITY_SEED = 20240619


@dataclass(frozen=True)
class Building:
    city_id: str
    x: float
    z: float
    width: float       # tamaño total en X
    depth: float       # tamaño total en Z
    height: float
    shade: float       # variación de color de la fachada


@dataclass(frozen=True)
class Tree:
    x: float
    z: float
    height: float
    width: float
    green: tuple[int, int, int]

    @property
    def trunk_radius(self) -> float:
        return 0.38 * self.width


@dataclass(frozen=True)
class StationProp:
    """Elemento sólido de una gasolinera (surtidor, pilar, tienda)."""
    station_id: str
    x: float
    z: float
    width: float
    depth: float
    kind: str


@dataclass
class WorldLayout:
    buildings: list[Building]
    trees: list[Tree]
    props: list[StationProp]


# ---------------------------------------------------------------------------
def build_layout(content: Content, config: GameConfig) -> WorldLayout:
    roads = RoadNetwork(content, config.truck.road_half_width)
    return WorldLayout(
        buildings=_place_buildings(content, config, roads),
        trees=_place_trees(content, config, roads),
        props=_place_station_props(content),
    )


# ---------------------------------------------------------------------------
def _place_buildings(content: Content, config: GameConfig,
                     roads: RoadNetwork) -> list[Building]:
    rng = random.Random(CITY_SEED)
    out: list[Building] = []
    half_road = config.truck.road_half_width

    for city in content.city_list():
        scale = city.size
        for ox, oz, h, sx, sz in CITY_BLOCKS:
            # El orden de las llamadas al RNG importa: cambiarlo mueve toda la
            # ciudad. Se consumen siempre las dos, y en este orden, incluso si
            # luego el edificio se descarta.
            height = h * scale * rng.uniform(0.85, 1.2)
            shade = rng.uniform(0.75, 1.05)

            bx = city.x + ox * scale
            bz = city.z + oz * scale

            # Un edificio encima de la carretera de entrada dejaría la ciudad
            # incomunicada. Se descarta solo, así que añadir una ruta nueva en
            # cities.json no obliga a recolocar nada a mano.
            radio = math.hypot(sx, sz) / 2.0
            if roads.distance_to_road(bx, bz) < half_road + radio + 1.5:
                continue

            out.append(Building(
                city_id=city.id,
                x=bx,
                z=bz,
                width=sx,
                depth=sz,
                height=height,
                shade=shade,
            ))
    return out


# ---------------------------------------------------------------------------
def _place_trees(content: Content, config: GameConfig,
                 roads: RoadNetwork) -> list[Tree]:
    cfg = config.world
    rng = random.Random(cfg.tree_seed)

    avoid = [(c.x, c.z, cfg.city_clear_radius) for c in content.city_list()]
    avoid += [(s.x, s.z, 24.0) for s in content.stations.values()]

    out: list[Tree] = []
    attempts = 0
    limit = cfg.tree_count * 6          # acotado: nunca un bucle abierto
    b = cfg.bounds - 20

    while len(out) < cfg.tree_count and attempts < limit:
        attempts += 1
        x = rng.uniform(-b, b)
        z = rng.uniform(-b, b)

        if any(dist2d(x, z, ax, az) < r for ax, az, r in avoid):
            continue
        if roads.distance_to_road(x, z) < 12.0:
            continue

        h = rng.uniform(4.5, 10.0)
        tw = rng.uniform(0.75, 1.35)
        green = (rng.randint(28, 62), rng.randint(95, 145), rng.randint(24, 52))
        out.append(Tree(x=x, z=z, height=h, width=tw, green=green))

    return out


# ---------------------------------------------------------------------------
def _place_station_props(content: Content) -> list[StationProp]:
    out: list[StationProp] = []
    for st in content.stations.values():
        # Surtidores
        for px in (-3.0, 3.0):
            out.append(StationProp(st.id, st.x + px, st.z, 1.2, 2.0, "pump"))
        # Pilares de la marquesina
        for px, pz in ((-7.5, -4.5), (7.5, -4.5), (-7.5, 4.5), (7.5, 4.5)):
            out.append(StationProp(st.id, st.x + px, st.z + pz, 0.5, 0.5, "pillar"))
        # Tienda
        out.append(StationProp(st.id, st.x, st.z + 9.0, 12.0, 5.0, "shop"))
    return out
