"""
Cámara
======
Sigue al camión y permite cambiar de vista con C.

El original bloqueaba el ratón (`mouse.locked = True`) pero **no lo usaba
para nada**: te secuestraba el cursor sin darte a cambio ninguna forma de
mirar alrededor, y solo había una vista fija. Aquí hay tres vistas y el ratón
se queda libre, porque no hace falta capturarlo.
"""
from __future__ import annotations

import math

from ursina import Vec3, camera

from config.settings import CameraConfig
from domain.truck_physics import TruckPhysics


def set_lens(**values) -> None:
    """Cambia el lente (`fov`, `clip_plane_near`...). Sin ventana no hay lente que cambiar."""
    if hasattr(camera, "lens"):
        for name, value in values.items():
            setattr(camera, name, value)


class CameraRig:
    def __init__(self, physics: TruckPhysics, config: CameraConfig):
        self.physics = physics
        self.config = config
        self.modes = list(config.modes)
        self.mode_index = 0

        self._snap()

    # ------------------------------------------------------------------
    @property
    def mode(self) -> str:
        return self.modes[self.mode_index]

    def cycle(self) -> str:
        self.mode_index = (self.mode_index + 1) % len(self.modes)
        self._snap()
        return self.mode

    # ------------------------------------------------------------------
    def _params(self) -> tuple[float, float]:
        """(distancia, altura) de la vista actual."""
        if self.mode == "far":
            return self.config.distance * 1.9, self.config.height * 2.1
        return self.config.distance, self.config.height

    def _forward(self) -> Vec3:
        rad = math.radians(self.physics.heading)
        return Vec3(math.sin(rad), 0, math.cos(rad))

    def _target_position(self) -> Vec3:
        p = self.physics
        fwd = self._forward()

        if self.mode == "cockpit":
            # Donde va la cabeza del conductor: se ve la trompa por delante.
            # Las paredes de la cabina no estorban porque solo tienen cara de
            # fuera, y desde dentro no se dibujan.
            return Vec3(p.x, 3.25, p.z) + fwd * 1.9

        distance, height = self._params()
        # A más velocidad, la cámara se abre un poco: da sensación de arrastre.
        speed_pull = min(1.0, abs(p.speed) / max(1.0, p.config.max_speed)) * 4.0
        return Vec3(p.x, 0, p.z) - fwd * (distance + speed_pull) + Vec3(0, height, 0)

    def _look_target(self) -> Vec3:
        p = self.physics
        fwd = self._forward()
        if self.mode == "cockpit":
            return Vec3(p.x, 1.6, p.z) + fwd * 30
        return Vec3(p.x, self.config.look_height, p.z) + fwd * 6

    def _aim(self) -> None:
        """
        Orienta la cámara SIN alabeo.

        `camera.look_at()` deja libre la rotación en Z y acaba metiendo roll:
        el horizonte sale torcido y el mundo parece inclinado. Calculando
        guiñada y cabeceo a mano y forzando `rotation_z = 0`, el horizonte
        queda siempre recto.
        """
        target = self._look_target()
        dx = target.x - camera.x
        dy = target.y - camera.y
        dz = target.z - camera.z

        horizontal = math.hypot(dx, dz)
        camera.rotation_y = math.degrees(math.atan2(dx, dz))
        camera.rotation_x = math.degrees(math.atan2(-dy, horizontal))
        camera.rotation_z = 0.0

    def _snap(self) -> None:
        set_lens(fov=self.config.cockpit_fov if self.mode == "cockpit" else self.config.fov)
        camera.position = self._target_position()
        self._aim()

    # ------------------------------------------------------------------
    def update(self, dt: float) -> None:
        target = self._target_position()

        if self.mode == "cockpit":
            # En cabina no se suaviza: iría flotando y marearía.
            camera.position = target
        else:
            t = min(self.config.smooth * dt, 1.0)
            camera.position = camera.position + (target - camera.position) * t

        self._aim()
