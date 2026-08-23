"""
Camiones Del Sur 3D
===================
Para jugar:  python main.py

Controles
---------
W / Flecha arriba   : acelerar
S / Flecha abajo    : frenar / marcha atrás
A / Flecha izquierda: girar a la izquierda
D / Flecha derecha  : girar a la derecha
R (cerca de ciudad) : reparar camión ($50)
B / ESPACIO         : abrir/cerrar tienda de mejoras
ESC                 : salir
"""
import math

from ursina import *

from config.settings import WINDOW_TITLE, WINDOW_WIDTH, WINDOW_HEIGHT
from data.cities import CITIES_INFO
from entities.truck import Truck
from entities.environment import Environment
from game.state import GameState
from game.jobs import create_job
from graphics.camera import TruckCamera
from graphics.hud import HUD
from graphics.shop import ShopUI


# ---------------------------------------------------------------------------
# Inicializar Ursina
# ---------------------------------------------------------------------------
app = Ursina(title=WINDOW_TITLE, borderless=False,
             size=(WINDOW_WIDTH, WINDOW_HEIGHT))
window.exit_button.visible = False


# ---------------------------------------------------------------------------
# Crear mundo y objetos
# ---------------------------------------------------------------------------
state = GameState()
env   = Environment()

start_city = CITIES_INFO["Bogotá"]
truck = Truck(position=Vec3(*start_city["pos"]), state=state)
state.current_job = create_job(state.truck_capacity)

# Llevar el camión a la ciudad de inicio del primer trabajo
sp = state.current_job["start_pos"]
truck.teleport(sp[0], sp[2])

cam_ctrl = TruckCamera(truck)
hud      = HUD(state)
shop_ui  = ShopUI(state, truck, cam_ctrl)


# ---------------------------------------------------------------------------
# Controlador central del juego
# ---------------------------------------------------------------------------
class GameManager(Entity):

    def update(self):
        cam_ctrl.follow()
        hud.refresh(truck)

        if state.mode == "shop":
            shop_ui.refresh_prices()
            return

        # ---- Lógica de juego ----
        job = state.current_job
        if job and not job["delivered"]:
            job["timer"] -= time.dt
            if job["timer"] <= 0:
                self._new_job()
                return

        # Chequear llegada a destino
        if job and not job["delivered"]:
            end = job["end_pos"]
            dist = math.sqrt((truck.x - end[0])**2 + (truck.z - end[2])**2)
            if dist < 30:
                bonus = int(job["timer"] / job["max_timer"] * job["reward"])
                state.money += job["reward"] + bonus
                job["delivered"] = True
                self._new_job()

        # Reparar camión (tecla R cerca de una ciudad)
        if held_keys['r']:
            for info in CITIES_INFO.values():
                cx, _, cz = info["pos"]
                if math.sqrt((truck.x - cx)**2 + (truck.z - cz)**2) < 35:
                    state.repair_truck()
                    break

    def input(self, key):
        if key in ('space', 'b'):
            shop_ui.toggle()
        if key == 'escape':
            application.quit()

    def _new_job(self):
        state.current_job = create_job(state.truck_capacity)
        sp = state.current_job["start_pos"]
        truck.teleport(sp[0], sp[2])


game_manager = GameManager()

# ---------------------------------------------------------------------------
app.run()
