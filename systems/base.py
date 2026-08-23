"""
Sistemas
========
Un sistema es una mecánica del juego aislada, con una única entrada:

    def update(self, dt: float, ctx: GameContext) -> None

Los sistemas no se conocen entre sí. Se comunican por el bus de eventos.
Añadir una mecánica (tráfico, clima, multas, fatiga del conductor) es crear
una clase aquí y registrarla — sin tocar ninguna de las existentes.

Eso es exactamente lo que no permitía el `GameManager.update` original, que
mezclaba temporizador, entrega, reparación e input en un único bloque.
"""
from __future__ import annotations

from core.context import GameContext


class System:
    """Base de todos los sistemas. `enabled=False` lo desconecta sin quitarlo."""

    name: str = "system"
    enabled: bool = True

    def start(self, ctx: GameContext) -> None:
        """Se llama una vez al entrar en la escena. Aquí van las suscripciones."""

    def update(self, dt: float, ctx: GameContext) -> None:
        """Se llama cada frame."""

    def stop(self, ctx: GameContext) -> None:
        """Se llama al salir de la escena. Aquí se sueltan las suscripciones."""


class SystemRunner:
    """Ejecuta los sistemas en orden. El orden importa: input -> física -> consecuencias."""

    def __init__(self, ctx: GameContext, systems: list[System]):
        self.ctx = ctx
        self.systems = systems
        self._started = False

    def start(self) -> None:
        for s in self.systems:
            s.start(self.ctx)
        self._started = True

    def update(self, dt: float) -> None:
        for s in self.systems:
            if s.enabled:
                s.update(dt, self.ctx)

    def stop(self) -> None:
        if not self._started:
            return
        for s in self.systems:
            s.stop(self.ctx)
        self._started = False

    def get(self, name: str) -> System | None:
        for s in self.systems:
            if s.name == name:
                return s
        return None
