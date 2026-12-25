"""
Menú principal
==============
El mundo del juego de fondo, con el camión en la plaza y la cámara dando la
vuelta despacio. Es el mismo mundo que se usa al jugar, así que al empezar una
partida no hay que esperar a que se construya.
"""
from __future__ import annotations

import math

from ursina import Entity, Func, Vec3, camera, window

from core.scene import Scene
from ui import theme
from world.camera_rig import set_lens

WIDTH = 0.60


class MenuScene(Scene):
    name = "menu"

    def on_enter(self, **kwargs) -> None:
        self._build_backdrop()
        self.root = Entity(parent=camera.ui)

        has_save = self.app.saves.exists()
        opciones = []
        if has_save:
            opciones.append(("Seguir la partida", self._continue))
        opciones.append(("Partida nueva", self._new_game))
        opciones.append(("Salir", self._quit))

        alto = 0.300 + len(opciones) * 0.092
        self.panel = Entity(parent=self.root)
        theme.card(self.panel, 0, alto / 2, WIDTH, alto, radius=0.018, drop=0.012)
        y, m = alto / 2, 0.050
        theme.text(self.panel, "Camiones", m, y - 0.080, 3.7, theme.TITLE)
        theme.text(self.panel, "del Sur", m, y - 0.158, 3.7, theme.TITLE, theme.BLUE)
        theme.text(self.panel, "Lleva la carga por toda Colombia", m, y - 0.222, 1.2,
                   tint=theme.MUTED)

        hueso = theme.rgb((244, 239, 226))
        for i, (label, fn) in enumerate(opciones):
            yy = y - 0.262 - i * 0.092
            principal = i == 0
            theme.button(self.panel, m, yy, WIDTH - 2 * m, 0.070,
                         theme.GOLD if principal else hueso, Func(fn),
                         edge=theme.DARK_GOLD if principal else theme.EDGE)
            theme.text(self.panel, label, WIDTH / 2, yy - 0.035, 1.35, theme.BOLD, align="center")
        self._place_panel()

    def _build_backdrop(self) -> None:
        from domain.truck_physics import TruckPhysics
        from world.truck_view import TruckView

        self.world = self.app.get_world()
        self.world.set_target(None)
        self.city = self.app.content.city_list()[0]
        physics = TruckPhysics(self.app.config.truck, bounds=self.app.config.world.bounds)
        physics.place_at(self.city.x, self.city.z, 0.0)
        primera = self.app.content.city(self.app.content.routes[0][1])
        physics.face_towards(primera.x, primera.z)
        self.truck_view = TruckView(physics)
        self.angle = physics.heading + 38.0
        self._move_camera(0.0)

    def _move_camera(self, dt: float) -> None:
        self.angle += dt * 2.4
        rad = math.radians(self.angle)
        set_lens(fov=52)
        camera.position = Vec3(self.city.x + math.sin(rad) * 21.5, 5.2,
                               self.city.z + math.cos(rad) * 21.5)
        # Se mira un poco a un lado, para dejarle sitio a la tarjeta.
        lado = Vec3(math.cos(rad), 0, -math.sin(rad)) * 5.4
        meta = Vec3(self.city.x, 3.4, self.city.z) + lado
        d = meta - camera.position
        camera.rotation_y = math.degrees(math.atan2(d.x, d.z))
        camera.rotation_x = math.degrees(math.atan2(-d.y, math.hypot(d.x, d.z)))
        camera.rotation_z = 0.0

    def _place_panel(self) -> None:
        ancho = window.aspect_ratio
        # A la izquierda si cabe con aire; si la ventana es angosta, al centro.
        self.panel.x = -ancho / 2 + 0.10 if ancho > 1.5 else -WIDTH / 2

    # ------------------------------------------------------------------
    def on_update(self, dt: float) -> None:
        self._move_camera(min(dt, 0.05))
        self._place_panel()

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
        destroy(self.truck_view)
        destroy(self.root)
