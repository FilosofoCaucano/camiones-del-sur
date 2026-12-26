"""
Carga de contenido
==================
Lee los JSON de content/data/ y los valida al arrancar.

La idea: añadir una ciudad, una carga o una mejora debe ser editar un
archivo de datos, no programar. Y si el archivo está mal, el juego debe
decir exactamente qué hay que arreglar en vez de reventar treinta segundos
después con un KeyError sin contexto.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"

# Los mapas del juego. Las cargas y las mejoras son las mismas en todos.
MAPAS = {"colombia": "cities.json", "valle": "valle.json"}


class ContentError(Exception):
    """JSON de contenido inválido. El mensaje dice qué arreglar."""


# ---------------------------------------------------------------------------
# Modelos
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class City:
    id: str
    name: str
    pos: tuple[float, float, float]
    color: tuple[float, float, float]
    size: float = 1.0
    fuel_price: float = 2.0
    services: tuple[str, ...] = ()

    @property
    def x(self) -> float:
        return self.pos[0]

    @property
    def z(self) -> float:
        return self.pos[2]

    def has(self, service: str) -> bool:
        return service in self.services


@dataclass(frozen=True)
class FuelStation:
    id: str
    name: str
    pos: tuple[float, float, float]
    fuel_price: float = 2.4

    @property
    def x(self) -> float:
        return self.pos[0]

    @property
    def z(self) -> float:
        return self.pos[2]


@dataclass(frozen=True)
class CargoType:
    id: str
    name: str
    weight: float
    base_reward: int
    time_limit: float
    fragile: float = 1.0
    color: tuple[float, float, float] = (0.7, 0.7, 0.7)


@dataclass(frozen=True)
class UpgradeDef:
    id: str
    name: str
    description: str
    base_cost: int
    cost_multiplier: float
    max_level: int
    effect: str
    increment: float
    unit: str = ""

    def cost_at(self, level: int) -> int:
        """Precio para pasar de `level` al siguiente."""
        return int(round(self.base_cost * (self.cost_multiplier ** (level - 1))))


@dataclass
class Content:
    mapa: str = "colombia"
    sea: str = "north"          # de qué lado queda el mar: north o west
    cities: dict[str, City] = field(default_factory=dict)
    routes: list[tuple[str, str]] = field(default_factory=list)
    stations: dict[str, FuelStation] = field(default_factory=dict)
    cargo: dict[str, CargoType] = field(default_factory=dict)
    upgrades: dict[str, UpgradeDef] = field(default_factory=dict)

    # -- accesos cómodos --
    def city(self, city_id: str) -> City:
        return self.cities[city_id]

    def city_list(self) -> list[City]:
        return list(self.cities.values())

    def cargo_list(self) -> list[CargoType]:
        return list(self.cargo.values())

    def upgrade_list(self) -> list[UpgradeDef]:
        return list(self.upgrades.values())

    @property
    def lightest_cargo_weight(self) -> float:
        return min(c.weight for c in self.cargo.values())

    def refuel_points(self) -> list[tuple[str, float, float, float]]:
        """(nombre, x, z, precio) de todo sitio donde se pueda repostar."""
        pts = [(c.name, c.x, c.z, c.fuel_price)
               for c in self.cities.values() if c.has("fuel")]
        pts += [(s.name, s.x, s.z, s.fuel_price) for s in self.stations.values()]
        return pts


# ---------------------------------------------------------------------------
# Validación
# ---------------------------------------------------------------------------
def _require(d: dict, key: str, where: str):
    if key not in d:
        raise ContentError(f"{where}: falta el campo obligatorio '{key}'")
    return d[key]


def _as_vec3(value, where: str) -> tuple[float, float, float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ContentError(
            f"{where}: 'pos' debe ser una lista de 3 numeros [X, Y, Z], se recibio {value!r}")
    try:
        return (float(value[0]), float(value[1]), float(value[2]))
    except (TypeError, ValueError):
        raise ContentError(f"{where}: 'pos' contiene valores no numericos: {value!r}")


def _as_color(value, where: str) -> tuple[float, float, float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ContentError(f"{where}: 'color' debe ser [R, G, B], se recibio {value!r}")
    out = []
    for component in value:
        try:
            f = float(component)
        except (TypeError, ValueError):
            raise ContentError(f"{where}: 'color' contiene un valor no numerico: {component!r}")
        if f > 1.0:
            # El fallo clasico al venir de ursina 5: colores en 0-255.
            raise ContentError(
                f"{where}: 'color' usa {f} y debe ir de 0.0 a 1.0 en ursina 8. "
                f"Divide entre 255 -> {f / 255:.3f}")
        if f < 0.0:
            raise ContentError(f"{where}: 'color' no puede ser negativo ({f})")
        out.append(f)
    return (out[0], out[1], out[2])


def _read_json(filename: str) -> dict:
    path = DATA_DIR / filename
    if not path.exists():
        raise ContentError(f"No se encuentra el archivo de contenido: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ContentError(
            f"{filename} no es JSON valido - linea {e.lineno}, columna {e.colno}: {e.msg}")


# ---------------------------------------------------------------------------
# Carga
# ---------------------------------------------------------------------------
def load_content(mapa: str = "colombia") -> Content:
    archivo = MAPAS.get(mapa, MAPAS["colombia"])
    content = Content(mapa=mapa if mapa in MAPAS else "colombia")

    # ---- Ciudades ----
    raw = _read_json(archivo)
    content.sea = raw.get("sea", "north")
    if content.sea not in ("north", "west"):
        raise ContentError(f"{archivo}: 'sea' vale '{content.sea}' y solo se admite north o west")
    for entry in _require(raw, "cities", archivo):
        where = f"{archivo} / ciudad '{entry.get('id', '?')}'"
        cid = _require(entry, "id", where)
        if cid in content.cities:
            raise ContentError(f"{where}: el id '{cid}' esta repetido")
        content.cities[cid] = City(
            id=cid,
            name=_require(entry, "name", where),
            pos=_as_vec3(_require(entry, "pos", where), where),
            color=_as_color(_require(entry, "color", where), where),
            size=float(entry.get("size", 1.0)),
            fuel_price=float(entry.get("fuel_price", 2.0)),
            services=tuple(entry.get("services", [])),
        )
    if len(content.cities) < 2:
        raise ContentError(
            f"{archivo}: hacen falta al menos 2 ciudades para poder generar trabajos")

    # ---- Rutas ----
    for pair in raw.get("routes", []):
        where = f"{archivo} / ruta {pair}"
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ContentError(f"{where}: una ruta debe ser [id_ciudad_a, id_ciudad_b]")
        a, b = pair
        for cid in (a, b):
            if cid not in content.cities:
                raise ContentError(f"{where}: la ciudad '{cid}' no existe en 'cities'")
        if a == b:
            raise ContentError(f"{where}: una ruta no puede unir una ciudad consigo misma")
        content.routes.append((a, b))

    # ---- Gasolineras ----
    for entry in raw.get("fuel_stations", []):
        where = f"{archivo} / gasolinera '{entry.get('id', '?')}'"
        sid = _require(entry, "id", where)
        content.stations[sid] = FuelStation(
            id=sid,
            name=_require(entry, "name", where),
            pos=_as_vec3(_require(entry, "pos", where), where),
            fuel_price=float(entry.get("fuel_price", 2.4)),
        )

    # ---- Cargas ----
    raw = _read_json("cargo.json")
    for entry in _require(raw, "cargo", "cargo.json"):
        where = f"cargo.json / carga '{entry.get('id', '?')}'"
        gid = _require(entry, "id", where)
        weight = float(_require(entry, "weight", where))
        if weight <= 0:
            raise ContentError(f"{where}: 'weight' debe ser mayor que 0")
        time_limit = float(_require(entry, "time_limit", where))
        if time_limit <= 0:
            raise ContentError(f"{where}: 'time_limit' debe ser mayor que 0")
        content.cargo[gid] = CargoType(
            id=gid,
            name=_require(entry, "name", where),
            weight=weight,
            base_reward=int(_require(entry, "base_reward", where)),
            time_limit=time_limit,
            fragile=float(entry.get("fragile", 1.0)),
            color=_as_color(entry.get("color", [0.7, 0.7, 0.7]), where),
        )
    if not content.cargo:
        raise ContentError("cargo.json: no hay ningun tipo de carga definido")

    # ---- Mejoras ----
    raw = _read_json("upgrades.json")
    valid_effects = {"capacity", "engine", "fuel_efficiency", "tank", "brakes", "chassis"}
    for entry in _require(raw, "upgrades", "upgrades.json"):
        where = f"upgrades.json / mejora '{entry.get('id', '?')}'"
        uid = _require(entry, "id", where)
        effect = _require(entry, "effect", where)
        if effect not in valid_effects:
            raise ContentError(
                f"{where}: 'effect' vale '{effect}' pero solo se admiten: "
                f"{', '.join(sorted(valid_effects))}")
        content.upgrades[uid] = UpgradeDef(
            id=uid,
            name=_require(entry, "name", where),
            description=entry.get("description", ""),
            base_cost=int(_require(entry, "base_cost", where)),
            cost_multiplier=float(entry.get("cost_multiplier", 1.5)),
            max_level=int(entry.get("max_level", 5)),
            effect=effect,
            increment=float(_require(entry, "increment", where)),
            unit=entry.get("unit", ""),
        )

    return content
