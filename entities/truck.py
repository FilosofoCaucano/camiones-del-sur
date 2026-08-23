from ursina import *
from ursina.models.procedural.cylinder import Cylinder
from config.settings import (
    TRUCK_MAX_SPEED, TRUCK_ACCELERATION,
    TRUCK_FRICTION, TRUCK_BRAKE, TRUCK_TURN_SPEED,
)


class Truck(Entity):
    """Camión 3D controlable por el jugador."""

    def __init__(self, position=Vec3(0, 0, 0), state=None):
        super().__init__(position=position)
        self._cyl       = Cylinder(8)
        self.state      = state
        self._speed     = 0.0
        self.max_speed  = TRUCK_MAX_SPEED
        self._wheels    = []
        self._build_body()

    # ------------------------------------------------------------------
    # Construcción visual
    # ------------------------------------------------------------------
    def _build_body(self):
        # Remolque
        Entity(parent=self, model='cube',
               color=color.rgb(230, 140, 60),
               scale=(2.2, 2.0, 6.5), position=(0, 1.0, 1.8))
        # Franja lateral remolque
        Entity(parent=self, model='cube',
               color=color.rgb(200, 110, 40),
               scale=(2.25, 0.3, 6.6), position=(0, 2.0, 1.8))
        # Cabina
        Entity(parent=self, model='cube',
               color=color.rgb(210, 55, 45),
               scale=(2.2, 2.5, 2.6), position=(0, 1.25, -3.3))
        # Techo cabina (aerodinámica)
        Entity(parent=self, model='cube',
               color=color.rgb(180, 40, 35),
               scale=(2.0, 0.6, 1.8), position=(0, 2.7, -2.8))
        # Parabrisas
        Entity(parent=self, model='cube',
               color=color.rgba(160, 210, 255, 180),
               scale=(2.05, 1.1, 0.12), position=(0, 1.9, -2.05))
        # Bumper frontal
        Entity(parent=self, model='cube',
               color=color.rgb(50, 50, 50),
               scale=(2.3, 0.55, 0.25), position=(0, 0.28, -4.5))
        # Rejilla frontal
        Entity(parent=self, model='cube',
               color=color.rgb(40, 40, 40),
               scale=(1.9, 0.7, 0.18), position=(0, 0.9, -4.5))
        # Faros (izq y der)
        for sx in (-0.75, 0.75):
            Entity(parent=self, model='cube',
                   color=color.rgb(255, 255, 200),
                   scale=(0.5, 0.3, 0.1), position=(sx, 0.75, -4.52))
        # Escape (tubo)
        Entity(parent=self, model=self._cyl,
               color=color.rgb(60, 60, 60),
               scale=(0.18, 1.2, 0.18), position=(-0.8, 3.0, -2.9))
        # Ruedas (6 en total: 2 delanteras, 4 traseras dobles)
        wheel_positions = [
            (-1.15, 0.45, -3.6), (1.15, 0.45, -3.6),   # delanteras
            (-1.25, 0.45,  0.5), (1.25, 0.45,  0.5),   # traseras delanteras
            (-1.25, 0.45,  2.8), (1.25, 0.45,  2.8),   # traseras traseras
        ]
        for wx, wy, wz in wheel_positions:
            w = Entity(parent=self, model=self._cyl,
                       color=color.rgb(30, 30, 30),
                       scale=(0.85, 0.42, 0.85),
                       position=(wx, wy, wz),
                       rotation=(0, 0, 90))
            Entity(parent=self, model=self._cyl,
                   color=color.rgb(90, 90, 90),
                   scale=(0.65, 0.46, 0.65),
                   position=(wx, wy, wz),
                   rotation=(0, 0, 90))
            self._wheels.append(w)

    # ------------------------------------------------------------------
    # Propiedades
    # ------------------------------------------------------------------
    @property
    def speed(self):
        return self._speed

    # ------------------------------------------------------------------
    # Lógica de conducción (se llama automáticamente por Ursina cada frame)
    # ------------------------------------------------------------------
    def update(self):
        if not self.state or self.state.mode != "playing":
            return
        if self.state.fuel <= 0:
            self._speed *= 0.97   # pierde inercia sin gasolina
            self.position += self.forward * self._speed * time.dt
            self.y = 0
            return

        dt = time.dt
        w  = held_keys['w'] or held_keys['up arrow']
        s  = held_keys['s'] or held_keys['down arrow']

        if w:
            self._speed = min(self._speed + TRUCK_ACCELERATION * dt, self.max_speed)
        elif s:
            if self._speed > 0.2:
                self._speed = max(self._speed - TRUCK_BRAKE * dt, 0)
            else:
                self._speed = max(self._speed - TRUCK_ACCELERATION * dt,
                                  -self.max_speed * 0.4)
        else:
            # Fricción natural
            if self._speed > 0:
                self._speed = max(self._speed - TRUCK_FRICTION * dt, 0)
            else:
                self._speed = min(self._speed + TRUCK_FRICTION * dt, 0)

        # Giro proporcional a la velocidad
        if abs(self._speed) > 0.5:
            steer = 0
            if held_keys['a'] or held_keys['left arrow']:
                steer = -1
            if held_keys['d'] or held_keys['right arrow']:
                steer = 1
            speed_ratio = abs(self._speed) / self.max_speed
            self.rotation_y += steer * TRUCK_TURN_SPEED * speed_ratio * dt

        # Mover
        prev_x, prev_z = self.x, self.z
        self.position += self.forward * self._speed * dt
        self.y = 0   # mantener al nivel del suelo

        # Girar ruedas
        dist = Vec3(self.x - prev_x, 0, self.z - prev_z).length()
        spin = self._speed * 120 * dt
        for w_entity in self._wheels:
            w_entity.rotation_z += spin

        # Consumo de combustible
        if dist > 0 and self.state:
            self.state.fuel = max(0.0,
                self.state.fuel - self.state.fuel_consumption * dist)

        # Daño por velocidad alta
        if abs(self._speed) > self.max_speed * 0.85:
            self.state.maintenance = max(0, self.state.maintenance - 0.015 * dt)

    # ------------------------------------------------------------------
    # Utilidades
    # ------------------------------------------------------------------
    def teleport(self, x, z):
        self.position  = Vec3(x, 0, z)
        self._speed    = 0.0
        self.rotation  = Vec3(0, 0, 0)
