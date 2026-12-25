"""
Sistema de desgaste
===================
El camión se estropea por conducir mal: exceso de velocidad, campo a través
y golpes contra el límite del mundo.

En el original la barra COND era decoración pura: se restaba 0.015 por
segundo (hacían falta ~1h51m para romper el camión) y, aunque llegase a cero,
la condición no afectaba absolutamente a nada. Aquí un camión maltratado
corre menos y cobra menos al entregar.
"""
from __future__ import annotations

from core.context import GameContext
from core.events import Events
from core.idiomas import t
from systems.base import System


class DamageSystem(System):
    name = "damage"

    def __init__(self):
        self._impact_cooldown = 0.0

    def update(self, dt: float, ctx: GameContext) -> None:
        cfg = ctx.config.damage
        truck = ctx.truck
        state = ctx.state

        if self._impact_cooldown > 0.0:
            self._impact_cooldown -= dt

        speed_ratio = abs(truck.speed) / max(1.0, truck.effective_max_speed(ctx.mods))

        # --- Ir pasado de vueltas ---
        if speed_ratio > cfg.speeding_threshold:
            exceso = (speed_ratio - cfg.speeding_threshold) / (1.0 - cfg.speeding_threshold)
            state.apply_damage(cfg.speeding_damage * exceso * dt, "speeding")

        # --- Campo a través ---
        if not ctx.mods.on_road and abs(truck.speed) > 2.0:
            factor = min(1.0, abs(truck.speed) / 20.0)
            state.apply_damage(cfg.offroad_damage * factor * dt, "offroad")

            # La carga frágil sufre el traqueteo más que el camión.
            job = state.current_job
            if job is not None and job.picked_up and job.fragile > 1.0:
                state.apply_damage(cfg.offroad_damage * 0.4 * (job.fragile - 1.0) * dt,
                                   "cargo_shake")

        # --- Golpes contra el borde del mundo ---
        if truck.hit_bounds and self._impact_cooldown <= 0.0:
            severity = truck.impact_severity()
            if severity > 0.15:
                state.apply_damage(cfg.collision_damage * severity, "collision")
                state.stats["collisions"] += 1
                self._impact_cooldown = 0.8
                ctx.bus.emit(Events.COLLISION, severity=severity)
                ctx.bus.emit(Events.NOTIFY, text=t("¡Golpe!"), kind="bad")
