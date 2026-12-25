"""
Sistema de combustible
======================
Gasta gasolina según lo que se conduce y avisa cuando queda poca.

En el original el combustible solo bajaba y **no había manera de repostar**:
unos 8 minutos de conducción y la partida quedaba muerta sin aviso ni
mensaje, con el camión derivando para siempre. Aquí el gasto depende de cómo
conduces, y `ServiceSystem` permite llenar el tanque.
"""
from __future__ import annotations

from core.context import GameContext
from core.events import Events
from core.idiomas import t
from systems.base import System


class FuelSystem(System):
    name = "fuel"

    def __init__(self):
        self._warned_low = False
        self._warned_empty = False

    def start(self, ctx: GameContext) -> None:
        # Al repostar, se rearman los avisos.
        self._on_refuel = ctx.bus.on(Events.TRUCK_REFUELED, self._reset_warnings)

    def stop(self, ctx: GameContext) -> None:
        ctx.bus.off(Events.TRUCK_REFUELED, self._on_refuel)

    def _reset_warnings(self, **_) -> None:
        self._warned_low = False
        self._warned_empty = False

    def update(self, dt: float, ctx: GameContext) -> None:
        cfg = ctx.config.fuel
        state = ctx.state
        truck = ctx.truck

        distance = truck.last_step_distance
        if distance > 0.0:
            rate = cfg.consumption_per_unit * state.fuel_efficiency

            # Ir a tope gasta más que ir suave.
            speed_ratio = abs(truck.speed) / max(1.0, ctx.config.truck.max_speed)
            rate *= 1.0 + cfg.speed_penalty * speed_ratio

            # Llevar carga gasta más.
            rate *= 1.0 + cfg.laden_penalty * ctx.mods.load_ratio

            # Campo a través gasta más.
            if not ctx.mods.on_road:
                rate *= 1.25

            state.consume_fuel(rate * distance)

        # --- Avisos ---
        if state.fuel <= 0.0:
            if not self._warned_empty:
                self._warned_empty = True
                name, price, dist = ctx.nearest_refuel()
                ctx.bus.emit(Events.NOTIFY,
                             text=t("Sin combustible. Lo más cerca: {sitio} ({n} m)",
                                    sitio=name, n=f"{dist:.0f}"),
                             kind="bad")
        elif state.fuel_fraction <= cfg.low_warning:
            if not self._warned_low:
                self._warned_low = True
                name, price, dist = ctx.nearest_refuel()
                ctx.bus.emit(Events.NOTIFY,
                             text=t("Queda poca gasolina. {sitio} está a {n} m",
                                    sitio=name, n=f"{dist:.0f}"),
                             kind="warn")
        else:
            self._warned_low = False
