"""
Sistema de conducción
=====================
Traduce el teclado a `Controls`, calcula en qué condiciones está el camión
(cargado / en asfalto / roto / sin gasolina) y avanza la física.

El input está aquí y en un solo sitio: si mañana quieres soportar mando o
remapear teclas, se cambia este archivo y nada más.
"""
from __future__ import annotations

from ursina import held_keys

from core.context import GameContext
from core.mathutils import clamp
from systems.base import System


class DrivingSystem(System):
    name = "driving"

    def update(self, dt: float, ctx: GameContext) -> None:
        truck = ctx.truck
        controls = ctx.controls
        mods = ctx.mods

        # --- Teclado -> intención ---
        if ctx.driving_enabled:
            forward = held_keys["w"] or held_keys["up arrow"]
            back = held_keys["s"] or held_keys["down arrow"]
            left = held_keys["a"] or held_keys["left arrow"]
            right = held_keys["d"] or held_keys["right arrow"]

            controls.throttle = 1.0 if forward else 0.0
            controls.brake = 1.0 if back else 0.0
            controls.steer = (1.0 if right else 0.0) - (1.0 if left else 0.0)
            controls.handbrake = bool(held_keys["shift"])
        else:
            # Panel abierto o pausa: el camión no se conduce solo.
            controls.throttle = 0.0
            controls.brake = 0.0
            controls.steer = 0.0
            controls.handbrake = True

        # --- Condiciones del camión ---
        job = ctx.state.current_job
        if job is not None and job.picked_up and not job.delivered:
            mods.load_ratio = clamp(job.weight / max(1.0, ctx.state.capacity), 0.0, 1.0)
        else:
            mods.load_ratio = 0.0

        mods.on_road = ctx.roads.is_on_road(truck.x, truck.z)
        mods.broken = ctx.state.is_broken
        mods.out_of_fuel = ctx.state.fuel <= 0.0
        mods.engine_bonus = ctx.state.engine_bonus
        mods.brake_bonus = ctx.state.brake_bonus

        # --- Avanzar ---
        truck.step(dt, controls, mods)

        # Distancia recorrida para las estadísticas de la partida.
        ctx.state.stats["distance"] += truck.last_step_distance
