"""
Aplicación
==========
Dueño del arranque, la ventana y el bucle principal.

El `main.py` original instanciaba `Ursina()` a nivel de módulo, así que solo
con **importar** el archivo se abría una ventana OpenGL. Eso hacía imposible
testear nada e imposible empezar una partida nueva sin reiniciar el proceso.

Aquí nada ocurre hasta que alguien llama a `Game().run()`.
"""
from __future__ import annotations

from ursina import Entity, Ursina, application, time, window

from config.settings import CONFIG, GameConfig
from content.loader import Content, ContentError, load_content
from core.events import EventBus
from core.save import SaveManager
from core.scene import SceneManager


class Game:
    def __init__(self, config: GameConfig | None = None):
        self.config = config or CONFIG
        self.bus = EventBus(debug=self.config.debug_events)
        self.saves = SaveManager()
        self.scenes = SceneManager()
        self.ctx = None
        self.ursina: Ursina | None = None

        # El contenido se carga ANTES de abrir la ventana: si un JSON está mal,
        # el error se ve en la consola y no detrás de una ventana en negro.
        self.content: Content = load_content()

    # ------------------------------------------------------------------
    def _setup_window(self) -> None:
        w = self.config.window
        self.ursina = Ursina(
            title=w.title,
            borderless=w.borderless,
            fullscreen=w.fullscreen,
            vsync=w.vsync,
            size=(w.width, w.height),
            development_mode=False,
        )
        window.exit_button.visible = False
        window.fps_counter.enabled = True

    def _register_scenes(self) -> None:
        from scenes.drive_scene import DriveScene
        from scenes.menu_scene import MenuScene

        self.scenes.register(MenuScene(self))
        self.scenes.register(DriveScene(self))

    # ------------------------------------------------------------------
    def run(self) -> None:
        self._setup_window()
        self._register_scenes()

        # Un único punto de entrada al frame. Todo lo demás cuelga de aquí,
        # en vez de que cada objeto tenga su propio `update` mágico suelto.
        game = self

        class _Loop(Entity):
            def update(self):
                game.scenes.update(time.dt)

            def input(self, key):
                game.scenes.input(key)

        self._loop = _Loop()
        self.scenes.go_to("menu")
        self.ursina.run()

    def quit(self) -> None:
        if self.ctx is not None:
            self.saves.save(self.ctx)
        application.quit()
