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

from datetime import datetime
from pathlib import Path

from panda3d.core import Filename
from ursina import Entity, Ursina, application, time, window

from config.settings import CONFIG, GameConfig
from content.loader import Content, ContentError, load_content
from core import idiomas
from core.events import EventBus, Events
from core.idiomas import t
from core.save import SaveManager, photos_folder
from core.scene import SceneManager

ICON = Path(__file__).resolve().parent.parent / "assets" / "icon.ico"


class Game:
    def __init__(self, config: GameConfig | None = None):
        self.config = config or CONFIG
        self.bus = EventBus(debug=self.config.debug_events)
        self.saves = SaveManager()
        self.scenes = SceneManager()
        self.ctx = None
        self.ursina: Ursina | None = None
        self._world = None

        # El contenido se carga ANTES de abrir la ventana: si un JSON está mal,
        # el error se ve en la consola y no detrás de una ventana en negro.
        self.content: Content = load_content(self.saves.map())

    # ------------------------------------------------------------------
    def _setup_window(self, window_type: str = "onscreen") -> None:
        w = self.config.window
        self.ursina = Ursina(
            title=w.title,
            icon=Filename.fromOsSpecific(str(ICON)),
            borderless=w.borderless,
            fullscreen=w.fullscreen,
            vsync=w.vsync,
            size=(w.width, w.height),
            development_mode=False,
            editor_ui_enabled=False,
            window_type=window_type,
        )

    def _register_scenes(self) -> None:
        from scenes.drive_scene import DriveScene
        from scenes.menu_scene import MenuScene

        self.scenes.register(MenuScene(self))
        self.scenes.register(DriveScene(self))

    def get_world(self):
        """
        El mundo se construye una sola vez y lo comparten el menú y la partida.
        El trazado es siempre el mismo, así que no hay nada que rehacer.
        """
        if self._world is None:
            from world.builder import WorldBuilder
            self._world = WorldBuilder(self.content, self.config)
        return self._world

    def use_map(self, mapa: str) -> None:
        """Cambia de mapa. Rehacer el mundo tarda cerca de un segundo."""
        if mapa == self.content.mapa:
            return
        self.content = load_content(mapa)
        if self._world is not None:
            self._world.destroy()
            self._world = None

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
                if key == "p":
                    game.take_photo()
                else:
                    game.scenes.input(key)

        self._loop = _Loop()
        self.scenes.go_to("menu")
        self.ursina.run()

    def take_photo(self) -> None:
        folder = photos_folder()
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / datetime.now().strftime("%Y-%m-%d_%H-%M-%S.png")
        if application.base.win.saveScreenshot(Filename.fromOsSpecific(str(path))):
            self.bus.emit(Events.NOTIFY, text=t("Foto guardada en {carpeta}", carpeta=folder.name), kind="good")

    def self_check(self) -> int:
        """
        Arranca todo sin ventana, conduce unos segundos y sale: `--comprobar`.
        Lo usa GitHub para saber que al ejecutable no le falta ningún archivo.
        """
        self.saves.path = self.saves.path.with_name("comprobacion.json")
        self._setup_window(window_type="none")
        self._register_scenes()
        self.scenes.go_to("menu")
        self.scenes.update(1 / 60)
        self.scenes.go_to("drive", load_save=False)
        for _ in range(120):
            self.scenes.update(1 / 60)
        for tecla in ("j", "j", "escape", "escape", "t", "t"):
            self.scenes.current.on_input(tecla)
            self.scenes.update(1 / 60)
        ok = self.saves.save(self.ctx) and not idiomas.faltan
        self.saves.delete()
        print(f"todo en orden: {self._world.triangle_count} triángulos" if ok
              else f"no se pudo guardar, o faltan traducciones: {idiomas.faltan}")
        return 0 if ok else 1

    def quit(self) -> None:
        if self.ctx is not None:
            self.saves.save(self.ctx)
        application.quit()
