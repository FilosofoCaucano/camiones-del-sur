"""
Física del camión
=================
Lógica pura: posición, rumbo y velocidad. **No importa ursina**, así que se
puede simular un viaje entero en un test en milisegundos, sin ventana.

La vista 3D (world/truck_view.py) se limita a copiar de aquí. Esa separación
es lo que permite tocar la conducción con confianza: si un cambio rompe algo,
lo dice un test, no un jugador.

Lo que aporta frente al original:
  - El peso de la carga afecta aceleración, velocidad punta, frenada y giro.
    (Antes `weight` solo servía para filtrar trabajos: conducir vacío o con
    30 t de mineral se sentía exactamente igual.)
  - Salirse del asfalto penaliza velocidad y agarre.
  - Un camión roto no rinde igual.
  - El mundo tiene límites: ya no se puede conducir al infinito.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from config.settings import TruckConfig
from core.mathutils import clamp, dist2d


@dataclass
class Controls:
    """Lo que pide el jugador este frame. Normalizado, sin saber de teclas."""
    throttle: float = 0.0    # 0..1
    brake: float = 0.0       # 0..1
    steer: float = 0.0       # -1 (izquierda) .. 1 (derecha)
    handbrake: bool = False


@dataclass
class TruckModifiers:
    """Cómo está el camión ahora mismo. Lo rellenan los sistemas cada frame."""
    load_ratio: float = 0.0      # 0 = vacío, 1 = a plena carga
    on_road: bool = True
    broken: bool = False
    out_of_fuel: bool = False
    engine_bonus: float = 0.0    # de la mejora de motor
    brake_bonus: float = 0.0     # de la mejora de frenos


class TruckPhysics:
    """Estado cinemático del camión en el plano XZ."""

    def __init__(self, config: TruckConfig, bounds: float = 640.0,
                 x: float = 0.0, z: float = 0.0, heading: float = 0.0):
        self.config = config
        self.bounds = bounds
        self.x = x
        self.z = z
        self.heading = heading      # grados; 0 = mirando a +Z (convención ursina)
        self.speed = 0.0            # unidades/s, negativo = marcha atrás

        # Diagnóstico, para HUD y sistemas
        self.distance_travelled = 0.0
        self.last_step_distance = 0.0
        self.hit_bounds = False

    # ------------------------------------------------------------------
    # Vector de avance
    # ------------------------------------------------------------------
    @property
    def forward(self) -> tuple[float, float]:
        rad = math.radians(self.heading)
        return (math.sin(rad), math.cos(rad))

    @property
    def speed_kmh(self) -> float:
        return abs(self.speed) * 3.6

    # ------------------------------------------------------------------
    # Límites efectivos según el estado del camión
    # ------------------------------------------------------------------
    def effective_max_speed(self, mods: TruckModifiers) -> float:
        cfg = self.config
        top = cfg.max_speed + mods.engine_bonus
        # Cargado se corre menos.
        top *= 1.0 - (1.0 - cfg.laden_speed_penalty) * clamp(mods.load_ratio, 0.0, 1.0)
        if not mods.on_road:
            top *= cfg.offroad_speed_factor
        if mods.broken:
            top *= 0.45
        return max(1.0, top)

    def effective_acceleration(self, mods: TruckModifiers) -> float:
        cfg = self.config
        accel = cfg.acceleration + mods.engine_bonus * 0.4
        accel *= 1.0 - (1.0 - cfg.laden_accel_penalty) * clamp(mods.load_ratio, 0.0, 1.0)
        if mods.broken:
            accel *= 0.5
        return max(0.5, accel)

    def effective_brake(self, mods: TruckModifiers) -> float:
        cfg = self.config
        brake = cfg.brake + mods.brake_bonus
        # Un camión cargado tarda mucho más en parar: esto es lo que obliga a
        # anticipar las curvas en vez de frenar encima de ellas.
        brake *= 1.0 - (1.0 - cfg.laden_brake_penalty) * clamp(mods.load_ratio, 0.0, 1.0)
        if not mods.on_road:
            brake *= cfg.offroad_grip_factor
        return max(2.0, brake)

    def effective_turn_speed(self, mods: TruckModifiers) -> float:
        cfg = self.config
        turn = cfg.turn_speed
        turn *= 1.0 - (1.0 - cfg.laden_turn_penalty) * clamp(mods.load_ratio, 0.0, 1.0)
        if not mods.on_road:
            turn *= cfg.offroad_grip_factor
        return max(5.0, turn)

    # ------------------------------------------------------------------
    # Paso de simulación
    # ------------------------------------------------------------------
    def step(self, dt: float, controls: Controls, mods: TruckModifiers) -> None:
        if dt <= 0.0:
            self.last_step_distance = 0.0
            return

        cfg = self.config
        top_speed = self.effective_max_speed(mods)

        if mods.out_of_fuel:
            # Sin gasolina no hay tracción, solo la inercia que queda.
            self._decay(dt, cfg.friction * 1.5)
        else:
            self._apply_drive(dt, controls, mods, top_speed)

        if controls.handbrake:
            self._decay(dt, self.effective_brake(mods) * 1.4)

        # Girar solo tiene sentido en movimiento, y cuanto más rápido, más gira.
        if abs(self.speed) > 0.5 and controls.steer != 0.0:
            grip = clamp(abs(self.speed) / top_speed, 0.0, 1.0)
            turn = self.effective_turn_speed(mods) * grip * dt
            # En marcha atrás el volante responde al revés, como en la realidad.
            direction = 1.0 if self.speed >= 0 else -1.0
            self.heading = (self.heading + controls.steer * turn * direction) % 360.0

        self._integrate(dt)

    def _apply_drive(self, dt: float, controls: Controls,
                     mods: TruckModifiers, top_speed: float) -> None:
        cfg = self.config
        accel = self.effective_acceleration(mods)
        brake = self.effective_brake(mods)

        if controls.throttle > 0.0:
            if self.speed < 0.0:
                # Yendo hacia atrás, el acelerador frena primero.
                self.speed = min(0.0, self.speed + brake * controls.throttle * dt)
            else:
                self.speed = min(top_speed, self.speed + accel * controls.throttle * dt)

        elif controls.brake > 0.0:
            if self.speed > 0.2:
                self.speed = max(0.0, self.speed - brake * controls.brake * dt)
            else:
                # Parado o casi: el mismo mando mete marcha atrás.
                reverse_max = -top_speed * cfg.reverse_ratio
                self.speed = max(reverse_max,
                                 self.speed - accel * controls.brake * dt)
        else:
            self._decay(dt, cfg.friction)

        # Si un modificador bajó el techo (te saliste del asfalto cargado), la
        # velocidad actual baja hacia él en vez de recortarse de golpe.
        if self.speed > top_speed:
            self.speed = max(top_speed, self.speed - brake * 0.8 * dt)

    def _decay(self, dt: float, rate: float) -> None:
        """Acerca la velocidad a cero, sin cruzarlo."""
        if self.speed > 0.0:
            self.speed = max(0.0, self.speed - rate * dt)
        elif self.speed < 0.0:
            self.speed = min(0.0, self.speed + rate * dt)

    def _integrate(self, dt: float) -> None:
        fx, fz = self.forward
        prev_x, prev_z = self.x, self.z

        self.x += fx * self.speed * dt
        self.z += fz * self.speed * dt

        # Límites del mundo: antes se podía conducir hasta el infinito y salir
        # del terreno hacia el vacío.
        self.hit_bounds = False
        if abs(self.x) > self.bounds or abs(self.z) > self.bounds:
            self.x = clamp(self.x, -self.bounds, self.bounds)
            self.z = clamp(self.z, -self.bounds, self.bounds)
            self.speed *= 0.3
            self.hit_bounds = True

        self.last_step_distance = dist2d(prev_x, prev_z, self.x, self.z)
        self.distance_travelled += self.last_step_distance

    # ------------------------------------------------------------------
    # Utilidades
    # ------------------------------------------------------------------
    def place_at(self, x: float, z: float, heading: float = 0.0) -> None:
        self.x = x
        self.z = z
        self.heading = heading % 360.0
        self.speed = 0.0

    def face_towards(self, tx: float, tz: float) -> None:
        """Orienta el camión hacia un punto. Se usa al aparecer en una ciudad."""
        self.heading = math.degrees(math.atan2(tx - self.x, tz - self.z)) % 360.0

    def impact_severity(self) -> float:
        """Cuánto duele un choque a la velocidad actual (0..1)."""
        return clamp(abs(self.speed) / max(1.0, self.config.max_speed), 0.0, 1.0)
