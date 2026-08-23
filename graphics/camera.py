from ursina import *
from config.settings import CAM_DISTANCE, CAM_HEIGHT, CAM_SMOOTH


class TruckCamera:
    """Cámara en tercera persona que sigue al camión suavemente."""

    def __init__(self, truck):
        self.truck = truck
        camera.position = truck.position + Vec3(0, CAM_HEIGHT, -CAM_DISTANCE)
        camera.look_at(truck)
        mouse.locked  = True
        mouse.visible = False

    def follow(self):
        truck = self.truck
        # Posición detrás y arriba del camión
        target = (truck.position
                  - truck.forward * CAM_DISTANCE
                  + Vec3(0, CAM_HEIGHT, 0))
        # Interpolación suave
        t = min(CAM_SMOOTH * time.dt, 1.0)
        camera.position = camera.position + (target - camera.position) * t
        camera.look_at(truck.position + Vec3(0, 2, 0))

    def unlock_mouse(self):
        mouse.locked  = False
        mouse.visible = True

    def lock_mouse(self):
        mouse.locked  = True
        mouse.visible = False
