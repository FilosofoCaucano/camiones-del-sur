"""
Contexto de partida
===================
La bolsa de dependencias que comparten los sistemas.

Es lo que sustituye a las variables globales del `main.py` original
(`state`, `truck`, `hud`, `shop_ui` sueltas a nivel de módulo, capturadas por
closure). Al pasar el contexto explícitamente:

  - se puede crear una partida nueva sin reiniciar el proceso,
  - se puede montar un contexto de prueba en un test,
  - cada sistema declara qué necesita en vez de alcanzar variables globales.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from config.settings import GameConfig
from content.loader import Content
from core.events import EventBus
from domain.collision import CollisionWorld, build_collision_world
from domain.layout import WorldLayout, build_layout
from domain.piloto import Piloto
from domain.roads import RoadNetwork
from domain.state import GameState
from domain.truck_physics import Controls, TruckModifiers, TruckPhysics


@dataclass
class GameContext:
    config: GameConfig
    content: Content
    bus: EventBus
    state: GameState
    truck: TruckPhysics
    roads: RoadNetwork
    layout: WorldLayout
    collision: CollisionWorld
    rng: random.Random = field(default_factory=random.Random)

    # Se refrescan cada frame; los sistemas leen y escriben aquí.
    controls: Controls = field(default_factory=Controls)
    mods: TruckModifiers = field(default_factory=TruckModifiers)

    # El piloto automático: la red se carga la primera vez que se usa.
    piloto: Piloto | None = None
    auto: bool = False

    paused: bool = False
    ui_blocking: bool = False    # hay un panel abierto: no se conduce

    @property
    def driving_enabled(self) -> bool:
        return not self.paused and not self.ui_blocking

    # -- consultas de proximidad que usan varios sistemas y la UI --
    def nearest_city(self):
        """(ciudad, distancia) de la ciudad más cercana."""
        from core.mathutils import dist2d
        best, best_d = None, float("inf")
        for city in self.content.city_list():
            d = dist2d(self.truck.x, self.truck.z, city.x, city.z)
            if d < best_d:
                best, best_d = city, d
        return best, best_d

    def nearest_refuel(self):
        """(nombre, precio, distancia) del punto de repostaje más cercano."""
        from core.mathutils import dist2d
        best, best_price, best_d = None, 0.0, float("inf")
        for name, x, z, price in self.content.refuel_points():
            d = dist2d(self.truck.x, self.truck.z, x, z)
            if d < best_d:
                best, best_price, best_d = name, price, d
        return best, best_price, best_d


def create_context(config: GameConfig, content: Content,
                   bus: EventBus, seed: int | None = None) -> GameContext:
    """Monta una partida nueva desde cero."""
    state = GameState(config, content, bus)
    state.refresh_tank_capacity()

    roads = RoadNetwork(content, half_width=config.truck.road_half_width)
    truck = TruckPhysics(config.truck, bounds=config.world.bounds)

    # El trazado se calcula UNA vez y lo comparten el mundo 3D y las
    # colisiones, para que lo que se ve y lo que choca no puedan discrepar.
    layout = build_layout(content, config)
    collision = build_collision_world(layout, content, config)

    return GameContext(
        config=config,
        content=content,
        bus=bus,
        state=state,
        truck=truck,
        roads=roads,
        layout=layout,
        collision=collision,
        rng=random.Random(seed),
    )
