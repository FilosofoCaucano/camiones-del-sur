"""
Escenas
=======
Una escena es una pantalla del juego con su propio ciclo de vida.

Es lo que el `main.py` original no tenía: al ser un script global con todo
creado al importar, no había forma de tener menú, pausa o fin de partida, ni
de empezar una partida nueva sin reiniciar el proceso. Con escenas, cada
pantalla crea lo suyo al entrar y lo destruye al salir.
"""
from __future__ import annotations


class Scene:
    name: str = "scene"

    def __init__(self, app):
        self.app = app

    # -- ciclo de vida --
    def on_enter(self, **kwargs) -> None:
        """Crear entidades, suscribirse a eventos."""

    def on_update(self, dt: float) -> None:
        """Un frame."""

    def on_input(self, key: str) -> None:
        """Una tecla."""

    def on_exit(self) -> None:
        """Destruir entidades y soltar suscripciones. Debe dejarlo todo limpio."""


class SceneManager:
    """Tiene una sola escena activa. El cambio se aplica entre frames."""

    def __init__(self):
        self.scenes: dict[str, Scene] = {}
        self.current: Scene | None = None
        self._pending: tuple[str, dict] | None = None

    def register(self, scene: Scene) -> None:
        self.scenes[scene.name] = scene

    def go_to(self, name: str, **kwargs) -> None:
        """
        Pide el cambio de escena. No se hace en el acto: cambiar de escena en
        mitad de un update destruiría entidades que el propio update sigue
        recorriendo.
        """
        if name not in self.scenes:
            raise KeyError(f"Escena desconocida: '{name}'. "
                           f"Registradas: {sorted(self.scenes)}")
        self._pending = (name, kwargs)

    def _apply_pending(self) -> None:
        if self._pending is None:
            return
        name, kwargs = self._pending
        self._pending = None

        if self.current is not None:
            self.current.on_exit()

        self.current = self.scenes[name]
        self.current.on_enter(**kwargs)

    # ------------------------------------------------------------------
    def update(self, dt: float) -> None:
        self._apply_pending()
        if self.current is not None:
            self.current.on_update(dt)

    def input(self, key: str) -> None:
        if self.current is not None and self._pending is None:
            self.current.on_input(key)
