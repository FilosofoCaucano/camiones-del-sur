"""
Vista 3D del camión
===================
Esta clase **no decide nada**: solo copia lo que dice `TruckPhysics` y lo
dibuja. Toda la conducción vive en domain/truck_physics.py, que es lógica
pura y testeable.

Arreglos frente al original:

  - **Ruedas.** Se creaban con `rotation=(0, 0, 90)` (correcto: eje a lo largo
    de X) y luego se hacía `rotation_z += spin`, que sigue rotando sobre Z
    global y saca la rueda de su orientación en vez de hacerla rodar. Ahora
    ruedan sobre su eje X local.
  - **Aro de la llanta.** El aro gris nunca se metía en `self._wheels`, así
    que la cubierta "giraba" y el aro se quedaba quieto, separándose.
  - **Colores.** `color.rgb(230, 140, 60)` en ursina 8 son floats fuera de
    rango y el camión salía blanco. Ahora `rgb32`.
  - **Remolque articulado**, que sigue al tractor con retraso, para que se
    note que llevas algo detrás.
"""
from __future__ import annotations

from ursina import Entity, Vec3, color, lerp
from ursina.models.procedural.cylinder import Cylinder

from core.mathutils import angle_diff
from domain.truck_physics import TruckPhysics


class TruckView(Entity):
    def __init__(self, physics: TruckPhysics, **kwargs):
        super().__init__(**kwargs)
        self.physics = physics
        self._cyl = Cylinder(10)

        self._wheels: list[Entity] = []
        self._wheel_spin = 0.0

        self.tractor = Entity(parent=self, name="tractor")
        self.trailer = Entity(parent=self, name="trailer")
        self._trailer_heading = physics.heading

        self._build_tractor()
        self._build_trailer()
        self.sync()

    # ------------------------------------------------------------------
    def _build_tractor(self) -> None:
        """
        OJO con el signo de Z: en ursina `forward` es +Z, así que la cabina va
        en Z POSITIVO. El código original ponía la cabina en Z negativo
        (`position=(0, 1.25, -3.3)`) y el remolque en positivo, de modo que el
        camión circulaba de culo: la cabina quedaba detrás, mirando a la
        cámara, y el remolque iba abriendo camino.
        """
        t = self.tractor

        # Chasis
        Entity(parent=t, model="cube", color=color.rgb32(45, 45, 50),
               scale=(2.0, 0.4, 5.2), position=(0, 0.75, 1.6))
        # Cabina
        Entity(parent=t, model="cube", color=color.rgb32(205, 55, 45),
               scale=(2.3, 2.5, 2.8), position=(0, 2.1, 3.2))
        # Techo aerodinámico
        Entity(parent=t, model="cube", color=color.rgb32(175, 40, 35),
               scale=(2.1, 0.7, 1.9), position=(0, 3.6, 2.7))
        # Parabrisas: ahora sí translúcido (antes el alfa 180 se volvía opaco)
        Entity(parent=t, model="cube", color=color.rgba32(150, 205, 255, 150),
               scale=(2.12, 1.2, 0.12), position=(0, 2.75, 4.55))
        # Rejilla y parachoques
        Entity(parent=t, model="cube", color=color.rgb32(38, 38, 42),
               scale=(2.0, 0.8, 0.2), position=(0, 1.5, 4.62))
        Entity(parent=t, model="cube", color=color.rgb32(55, 55, 60),
               scale=(2.4, 0.6, 0.3), position=(0, 0.75, 4.65))
        # Faros
        for sx in (-0.8, 0.8):
            Entity(parent=t, model="cube", color=color.rgb32(255, 248, 205),
                   scale=(0.55, 0.32, 0.12), position=(sx, 1.15, 4.68))
        # Tubos de escape, detrás de la cabina
        for sx in (-1.05, 1.05):
            Entity(parent=t, model=self._cyl, color=color.rgb32(120, 122, 128),
                   scale=(0.2, 2.6, 0.2), position=(sx, 3.0, 2.2))
        # Depósitos laterales
        for sx in (-1.15, 1.15):
            Entity(parent=t, model=self._cyl, color=color.rgb32(165, 168, 175),
                   scale=(0.7, 1.7, 0.7), position=(sx, 0.9, 1.2),
                   rotation=(90, 0, 0))
        # Quinta rueda (el enganche)
        Entity(parent=t, model="cube", color=color.rgb32(70, 70, 75),
               scale=(1.6, 0.25, 1.6), position=(0, 1.05, 0.4))

        # Ruedas: eje directriz delante, eje motriz detrás
        for wx, wz in ((-1.15, 3.5), (1.15, 3.5), (-1.2, 0.6), (1.2, 0.6)):
            self._add_wheel(t, wx, 0.75, wz)

    def _build_trailer(self) -> None:
        """El remolque va detrás del tractor, o sea en Z negativo."""
        tr = self.trailer

        # Caja. Se levanta hasta y=3.0 (base en 1.5) para que las ruedas
        # queden por debajo y se vean; antes la base caía en 1.1 y las
        # engullía.
        Entity(parent=tr, model="cube", color=color.rgb32(228, 232, 236),
               scale=(2.5, 3.0, 9.0), position=(0, 3.0, -4.2))
        # Franjas
        for y in (1.9, 4.0):
            Entity(parent=tr, model="cube", color=color.rgb32(210, 120, 45),
                   scale=(2.54, 0.35, 9.02), position=(0, y, -4.2))
        # Portón trasero
        Entity(parent=tr, model="cube", color=color.rgb32(150, 152, 158),
               scale=(2.45, 2.8, 0.15), position=(0, 3.0, -8.72))
        # Chasis del remolque
        Entity(parent=tr, model="cube", color=color.rgb32(60, 60, 65),
               scale=(1.8, 0.3, 9.4), position=(0, 1.0, -4.0))
        # Faldón antiempotramiento
        Entity(parent=tr, model="cube", color=color.rgb32(70, 70, 75),
               scale=(2.3, 0.25, 0.2), position=(0, 0.55, -8.6))
        # Pilotos traseros
        for sx in (-1.0, 1.0):
            Entity(parent=tr, model="cube", color=color.rgb32(200, 40, 30),
                   scale=(0.35, 0.3, 0.1), position=(sx, 1.3, -8.8))

        # Ejes traseros dobles, algo más abiertos que la caja para que asomen
        for wx, wz in ((-1.32, -5.8), (1.32, -5.8), (-1.32, -7.4), (1.32, -7.4)):
            self._add_wheel(tr, wx, 0.75, wz)

    def _add_wheel(self, parent: Entity, x: float, y: float, z: float) -> None:
        """
        Una rueda es un pivote que rota + la geometría dentro.

        Separar el pivote de la geometría es lo que arregla el bug original:
        el eje de giro queda fijo y solo cambia el ángulo de rodadura, sin
        desalinear nada. Además el aro va dentro del pivote, así que gira con
        la cubierta en vez de quedarse atrás.
        """
        pivot = Entity(parent=parent, position=(x, y, z))

        Entity(parent=pivot, model=self._cyl, color=color.rgb32(28, 28, 30),
               scale=(1.5, 0.42, 1.5), rotation=(0, 0, 90))
        Entity(parent=pivot, model=self._cyl, color=color.rgb32(140, 142, 148),
               scale=(0.85, 0.46, 0.85), rotation=(0, 0, 90))

        self._wheels.append(pivot)

    # ------------------------------------------------------------------
    def sync(self, dt: float = 0.0) -> None:
        """Copia la física a la escena. Se llama una vez por frame."""
        p = self.physics
        self.position = Vec3(p.x, 0, p.z)
        self.tractor.rotation_y = 0
        self.rotation_y = p.heading

        # El remolque persigue al tractor con retraso: da la sensación de
        # articulado sin necesidad de simular física de dos cuerpos.
        if dt > 0.0:
            diff = angle_diff(self._trailer_heading, p.heading)
            follow = 3.5 if abs(p.speed) > 1.0 else 8.0
            self._trailer_heading += diff * min(1.0, follow * dt)
            self.trailer.rotation_y = angle_diff(p.heading, self._trailer_heading)

        # Rodadura: sobre el eje X del pivote, que es el correcto.
        if dt > 0.0:
            self._wheel_spin += p.speed * 55.0 * dt
            self._wheel_spin %= 360.0
            for pivot in self._wheels:
                pivot.rotation_x = self._wheel_spin
