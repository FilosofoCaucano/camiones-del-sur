import math
import random

from ursina import *
from ursina.models.procedural.cylinder import Cylinder
from data.cities import CITIES_INFO


class Environment:
    """Crea el mundo 3D: terreno, carreteras, ciudades y decoraciones."""

    def __init__(self):
        self._trunk_cyl = Cylinder(6)
        self._create_terrain()
        self._create_sky()
        self._create_roads()
        self._create_cities()
        self._create_trees()
        self._create_sun()

    # ------------------------------------------------------------------
    def _create_terrain(self):
        Entity(model='plane', scale=(1200, 1, 1200),
               color=color.rgb(55, 130, 50), texture='white_cube',
               texture_scale=(150, 150))

    def _create_sky(self):
        sky = Sky()
        sky.color = color.rgb(95, 165, 245)

    def _create_roads(self):
        city_list = list(CITIES_INFO.items())
        for i, (n1, c1) in enumerate(city_list):
            for n2, c2 in city_list[i+1:]:
                p1 = Vec3(*c1["pos"])
                p2 = Vec3(*c2["pos"])
                mid    = (p1 + p2) / 2
                length = (p2 - p1).length()
                dx, dz = p2.x - p1.x, p2.z - p1.z
                angle  = math.degrees(math.atan2(dx, dz))

                # Asfalto
                Entity(model='cube', color=color.rgb(55, 55, 55),
                       position=mid + Vec3(0, 0.04, 0),
                       scale=(10, 0.08, length),
                       rotation=(0, angle, 0))
                # Arcén blanco (bordes)
                for side in (-1, 1):
                    Entity(model='cube', color=color.rgb(220, 220, 220),
                           position=mid + Vec3(0, 0.06, 0),
                           scale=(0.4, 0.08, length),
                           rotation=(0, angle, 0))
                # Línea central discontinua
                Entity(model='cube', color=color.rgb(255, 210, 0),
                       position=mid + Vec3(0, 0.07, 0),
                       scale=(0.3, 0.08, length * 0.95),
                       rotation=(0, angle, 0))

    def _create_cities(self):
        for name, info in CITIES_INFO.items():
            pos   = Vec3(*info["pos"])
            c     = info["color"]
            col   = color.rgb(int(c[0]*255), int(c[1]*255), int(c[2]*255))

            # Plataforma (suelo urbano)
            Entity(model='plane', color=color.rgb(105, 105, 105),
                   position=pos + Vec3(0, 0.06, 0), scale=(60, 1, 60))

            # Edificios con alturas variadas
            layouts = [
                (-12, -12, 10, 8,  8),
                ( 12, -12, 14, 8,  8),
                (-12,  12, 18, 8,  8),
                ( 12,  12, 12, 8,  8),
                (  0,   0, 22, 10, 10),
                ( -6,   6,  8, 6,  6),
                (  6,  -6,  9, 6,  6),
            ]
            for ox, oz, h, sx, sz in layouts:
                Entity(model='cube', color=col,
                       position=pos + Vec3(ox, h/2, oz),
                       scale=(sx, h, sz))
                # Ventanas (quad oscuro sobre la fachada)
                Entity(model='cube', color=color.rgb(40, 50, 70),
                       position=pos + Vec3(ox, h/2, oz + sz/2 + 0.05),
                       scale=(sx*0.7, h*0.6, 0.1))

            # Zona de carga/descarga (indicador verde)
            Entity(model='plane', color=color.rgb(30, 200, 80),
                   position=pos + Vec3(0, 0.12, 0), scale=(18, 1, 18))

            # Letrero flotante con nombre
            Text(text=name, position=pos + Vec3(0, 30, 0),
                 color=color.white, scale=20, billboard=True)

    def _create_trees(self):
        rng = random.Random(1337)
        for _ in range(300):
            x = rng.uniform(-600, 600)
            z = rng.uniform(-600, 600)
            too_close = any(
                math.sqrt((x - info["pos"][0])**2 + (z - info["pos"][2])**2) < 60
                for info in CITIES_INFO.values()
            )
            if too_close:
                continue
            h  = rng.uniform(4, 9)
            tx = rng.uniform(0.7, 1.3)
            # Tronco
            Entity(model=self._trunk_cyl, color=color.rgb(100, 60, 25),
                   position=(x, h*0.3, z), scale=(0.35*tx, h*0.55, 0.35*tx))
            # Copa
            Entity(model='sphere', color=color.rgb(30 + rng.randint(0,30),
                                                    100 + rng.randint(0,40),
                                                    25 + rng.randint(0,20)),
                   position=(x, h*0.88, z), scale=(tx*2.8, tx*2.8, tx*2.8))

    def _create_sun(self):
        DirectionalLight(shadows=True, rotation=(40, -60, 0))
        AmbientLight(color=color.rgba(180, 180, 220, 128))
