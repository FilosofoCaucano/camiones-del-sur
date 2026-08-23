"""
Menú principal
==============
El juego original arrancaba directo a conducir y ESC mataba el proceso.
"""
from __future__ import annotations

from ursina import Button, Entity, Func, Text, camera, color, window

from core.scene import Scene


class MenuScene(Scene):
    name = "menu"

    def on_enter(self, **kwargs) -> None:
        self.root = Entity(parent=camera.ui)

        Entity(parent=self.root, model="quad",
               color=color.rgba32(10, 14, 26, 255),
               scale=(2.2, 1.2), z=0.2)

        Text(parent=self.root, text="CAMIONES DEL SUR",
             origin=(0, 0), position=(0, 0.30), scale=3.4,
             color=color.rgb32(255, 200, 80))
        Text(parent=self.root, text="Simulador de transporte",
             origin=(0, 0), position=(0, 0.235), scale=1.2,
             color=color.rgb32(160, 168, 185))

        has_save = self.app.saves.exists()

        opciones = []
        if has_save:
            opciones.append(("Continuar partida", self._continue))
        opciones.append(("Partida nueva", self._new_game))
        opciones.append(("Salir", self._quit))

        for i, (label, fn) in enumerate(opciones):
            y = 0.08 - i * 0.10
            btn = Button(parent=self.root, model="quad", text="",
                         color=color.rgba32(34, 42, 66, 255),
                         highlight_color=color.rgba32(58, 74, 112, 255),
                         scale=(0.44, 0.075), position=(0, y), z=0.05)
            btn.on_click = Func(fn)
            Text(parent=self.root, text=label, origin=(0, 0),
                 position=(0, y), scale=1.4, color=color.white, z=0.04)

        Text(parent=self.root,
             text="W/S conducir   A/D girar   C cámara   F repostar   "
                  "R reparar   T taller   J encargos",
             origin=(0, 0), position=(0, -0.34), scale=0.9,
             color=color.rgb32(130, 138, 158))

        if has_save:
            Text(parent=self.root, text="Se encontró una partida guardada",
                 origin=(0, 0), position=(0, -0.40), scale=0.9,
                 color=color.rgb32(120, 200, 140))

    def _continue(self) -> None:
        self.app.scenes.go_to("drive", load_save=True)

    def _new_game(self) -> None:
        self.app.saves.delete()
        self.app.scenes.go_to("drive", load_save=False)

    def _quit(self) -> None:
        self.app.quit()

    def on_input(self, key: str) -> None:
        if key == "escape":
            self.app.quit()
        elif key == "enter":
            self.app.scenes.go_to("drive", load_save=self.app.saves.exists())

    def on_exit(self) -> None:
        from ursina import destroy
        destroy(self.root)
