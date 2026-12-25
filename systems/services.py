"""
Sistema de servicios
====================
Repostar y reparar cuando estás parado en una ciudad o gasolinera.

El original tenía `held_keys['r']` suelto dentro del update principal, que
reparaba en bucle sin ningún aviso en pantalla de que hubiera pasado algo.
Y no existía nada equivalente para la gasolina.

Aquí el sistema solo publica *qué se puede hacer aquí*; el HUD lo muestra y
la escena traduce la tecla. La mecánica no sabe nada de teclado.
"""
from __future__ import annotations

from dataclasses import dataclass

from core.context import GameContext
from core.events import Events
from core.idiomas import t
from core.mathutils import dist2d
from systems.base import System


@dataclass
class ServicePoint:
    """El sitio en el que estás parado y lo que ofrece."""
    name: str
    can_refuel: bool = False
    can_repair: bool = False
    can_shop: bool = False
    fuel_price: float = 2.0


class ServiceSystem(System):
    name = "services"

    def __init__(self):
        self.current: ServicePoint | None = None

    def update(self, dt: float, ctx: GameContext) -> None:
        self.current = self._detect(ctx)

    def _detect(self, ctx: GameContext) -> ServicePoint | None:
        truck = ctx.truck
        # Hay que estar prácticamente parado: no se reposta a 90 km/h.
        if abs(truck.speed) > 4.0:
            return None

        radius = ctx.config.world.city_service_radius

        for city in ctx.content.city_list():
            if dist2d(truck.x, truck.z, city.x, city.z) < radius:
                return ServicePoint(
                    name=city.name,
                    can_refuel=city.has("fuel"),
                    can_repair=city.has("repair"),
                    can_shop=city.has("shop"),
                    fuel_price=city.fuel_price,
                )

        for st in ctx.content.stations.values():
            if dist2d(truck.x, truck.z, st.x, st.z) < 18.0:
                return ServicePoint(name=st.name, can_refuel=True,
                                    fuel_price=st.fuel_price)
        return None

    # ------------------------------------------------------------------
    # Acciones que dispara la escena
    # ------------------------------------------------------------------
    def try_refuel(self, ctx: GameContext) -> bool:
        sp = self.current
        if sp is None or not sp.can_refuel:
            ctx.bus.emit(Events.NOTIFY,
                         text=t("Párate en una gasolinera para repostar"), kind="warn")
            return False
        return ctx.state.refuel(sp.fuel_price)

    def try_repair(self, ctx: GameContext) -> bool:
        sp = self.current
        if sp is None or not sp.can_repair:
            ctx.bus.emit(Events.NOTIFY,
                         text=t("Párate en un taller para reparar"), kind="warn")
            return False
        return ctx.state.repair()

    def can_shop(self) -> bool:
        return self.current is not None and self.current.can_shop
