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
from core.events import Events
from core.idiomas import t
from core.mathutils import clamp
from domain.piloto import Piloto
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
            if ctx.auto and (forward or back or left or right or controls.handbrake):
                ctx.auto = False
                ctx.bus.emit(Events.NOTIFY, text=t("Vuelves a manejar tú"), kind="info")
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

        if ctx.auto and ctx.driving_enabled:
            self._maneja_la_red(dt, ctx)

        # --- Avanzar ---
        truck.step(dt, controls, mods)

        # Distancia recorrida para las estadísticas de la partida.
        ctx.state.stats["distance"] += truck.last_step_distance

    # ------------------------------------------------------------------
    # Piloto automático
    # ------------------------------------------------------------------
    def cambiar_piloto(self, ctx: GameContext) -> None:
        """La tecla I: le entrega el volante a la red, o se lo quita."""
        if ctx.auto:
            ctx.auto = False
            ctx.bus.emit(Events.NOTIFY, text=t("Vuelves a manejar tú"), kind="info")
        elif ctx.state.current_job is None:
            ctx.bus.emit(Events.NOTIFY, text=t("Escoge primero un encargo, con J"), kind="warn")
        elif not ctx.roads.is_on_road(ctx.truck.x, ctx.truck.z):
            ctx.bus.emit(Events.NOTIFY, text=t("La red arranca desde la vía"), kind="warn")
        else:
            ctx.piloto = ctx.piloto or Piloto(ctx.content, ctx.roads)
            ctx.piloto.destino = None
            ctx.auto = True
            ctx.bus.emit(Events.NOTIFY, text=t("Maneja la red neuronal"), kind="good")

    def _maneja_la_red(self, dt: float, ctx: GameContext) -> None:
        job = ctx.state.current_job
        if job is None:
            ctx.auto = False
            ctx.bus.emit(Events.NOTIFY, text=t("Listo el encargo: el volante es tuyo"), kind="info")
            return
        destino = job.end_city if job.picked_up else job.start_city
        if destino != ctx.piloto.destino and not ctx.piloto.ir_a(destino, ctx.truck.x, ctx.truck.z):
            ctx.auto = False
            ctx.bus.emit(Events.NOTIFY, text=t("No hay carretera hasta allá"), kind="info")
            return
        ctx.piloto.manejar(dt, ctx.truck, ctx.mods, ctx.controls)
