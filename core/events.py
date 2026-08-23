"""
Bus de eventos
==============
El punto de extensión principal del juego.

En vez de que `main` llame a mano a cada sistema, quien hace algo
interesante lo anuncia y quien tenga interés escucha:

    bus.emit("job_delivered", job=job, payout=1200)

Añadir una mecánica nueva (logros, sonido, estadísticas, misiones) pasa a
ser: crear un archivo y suscribirse. No se toca ningún archivo existente.

No importa ursina a propósito: se puede testear sin abrir una ventana.
"""
from __future__ import annotations

import traceback
from collections import defaultdict
from typing import Callable


class EventBus:
    def __init__(self, debug: bool = False):
        self._listeners: dict[str, list[Callable]] = defaultdict(list)
        self.debug = debug

    def on(self, event: str, callback: Callable) -> Callable:
        """Suscribe `callback` a `event`. Devuelve el callback para poder soltarlo luego."""
        self._listeners[event].append(callback)
        return callback

    def off(self, event: str, callback: Callable) -> None:
        if callback in self._listeners.get(event, []):
            self._listeners[event].remove(callback)

    def clear(self, event: str | None = None) -> None:
        """Suelta los oyentes de un evento, o todos. Se usa al cambiar de escena."""
        if event is None:
            self._listeners.clear()
        else:
            self._listeners.pop(event, None)

    def emit(self, event: str, **payload) -> None:
        """
        Avisa a los suscriptores. Un oyente que falle no puede tumbar a los
        demás ni romper el frame: se registra y se sigue.
        """
        if self.debug:
            print(f"[event] {event} {payload}")
        # Copia de la lista: un oyente puede suscribir o desuscribir durante el emit.
        for cb in list(self._listeners.get(event, [])):
            try:
                cb(**payload)
            except Exception:
                print(f"[event] ERROR en un oyente de '{event}':")
                traceback.print_exc()


# Nombres de eventos en un solo sitio, para que no se escapen typos.
class Events:
    # Trabajos
    JOB_ACCEPTED   = "job_accepted"
    JOB_DELIVERED  = "job_delivered"
    JOB_FAILED     = "job_failed"
    CARGO_LOADED   = "cargo_loaded"

    # Economía
    MONEY_CHANGED  = "money_changed"
    UPGRADE_BOUGHT = "upgrade_bought"
    PURCHASE_DENIED = "purchase_denied"

    # Camión
    TRUCK_REPAIRED = "truck_repaired"
    TRUCK_REFUELED = "truck_refueled"
    FUEL_EMPTY     = "fuel_empty"
    TRUCK_DAMAGED  = "truck_damaged"
    TRUCK_BROKEN   = "truck_broken"
    COLLISION      = "collision"

    # Flujo de juego
    GAME_STARTED   = "game_started"
    GAME_OVER      = "game_over"
    SCENE_CHANGED  = "scene_changed"
    NOTIFY         = "notify"      # mensaje corto para el HUD
