"""
Construcción del mundo 3D
=========================
Terreno, carreteras, ciudades, gasolineras y vegetación.

Tres arreglos importantes respecto al original:

1. **Colores.** Todo el proyecto usaba `color.rgb(230, 140, 60)`. En ursina 5
   eso eran valores 0-255, pero desde ursina 6 `color.rgb()` espera floats
   0.0-1.0 y NO normaliza: pasaba `Color(230.0, 140.0, 60.0)`, que el GPU
   recorta a 1.0. Resultado: todo el juego se veía blanco quemado y todas las
   transparencias (HUD, parabrisas) salían opacas. Aquí se usa `rgb32/rgba32`,
   que sí toman 0-255.

2. **Arcenes de la carretera.** El original hacía `for side in (-1, 1)` y
   luego no usaba `side` para nada: las dos franjas blancas se creaban
   superpuestas en el centro del asfalto en vez de en los bordes. Aquí se
   desplazan por la perpendicular de verdad.

3. **Rendimiento.** El original creaba ~700 Entity sueltas (unas 540 solo de
   árboles), una llamada de dibujado cada una. Aquí la vegetación y los
   edificios se fusionan con `combine()` en unas pocas mallas.
"""
from __future__ import annotations

import math
import random

from ursina import (AmbientLight, DirectionalLight, Entity, Sky, Text, Vec3,
                    color)
from ursina.models.procedural.cylinder import Cylinder

from config.settings import GameConfig
from content.loader import Content
from core.mathutils import dist2d


class WorldBuilder:
    """Crea la escenografía. Todo cuelga de `self.root` para poder destruirla de golpe."""

    def __init__(self, content: Content, config: GameConfig):
        self.content = content
        self.config = config
        self.root = Entity(name="world_root")
        self.labels: list[Entity] = []

        self._trunk_model = Cylinder(6)
        self._pole_model = Cylinder(8)

        self._build_sky()
        self._build_terrain()
        self._build_roads()
        self._build_cities()
        self._build_stations()
        self._build_vegetation()
        self._build_lighting()

    def destroy(self) -> None:
        from ursina import destroy
        destroy(self.root)

    # ------------------------------------------------------------------
    def _build_sky(self) -> None:
        self.sky = Sky(color=color.rgb32(120, 175, 245))

    def _build_terrain(self) -> None:
        size = self.config.world.terrain_size
        Entity(parent=self.root, model="plane",
               scale=(size, 1, size),
               color=color.rgb32(72, 122, 58),
               texture="white_cube",
               texture_scale=(size / 8, size / 8))

        # Muro perimetral bajo: da un límite visible al mundo, en vez de que
        # el terreno simplemente se acabe en el vacío.
        b = self.config.world.bounds + 6
        for sx, sz, w, d in ((0, -b, b * 2, 2), (0, b, b * 2, 2),
                             (-b, 0, 2, b * 2), (b, 0, 2, b * 2)):
            Entity(parent=self.root, model="cube",
                   color=color.rgb32(90, 90, 95),
                   position=(sx, 1.5, sz), scale=(w, 3, d))

    # ------------------------------------------------------------------
    def _build_roads(self) -> None:
        half = self.config.truck.road_half_width
        roads = Entity(parent=self.root, name="roads")

        for a_id, b_id in self.content.routes:
            a = self.content.city(a_id)
            b = self.content.city(b_id)
            p1 = Vec3(a.x, 0, a.z)
            p2 = Vec3(b.x, 0, b.z)
            mid = (p1 + p2) / 2
            length = (p2 - p1).length()
            angle = math.degrees(math.atan2(p2.x - p1.x, p2.z - p1.z))

            # Vector "derecha" de la carretera, para colocar los bordes.
            rad = math.radians(angle)
            right = Vec3(math.cos(rad), 0, -math.sin(rad))

            # Asfalto
            Entity(parent=roads, model="cube",
                   color=color.rgb32(58, 58, 62),
                   position=mid + Vec3(0, 0.04, 0),
                   scale=(half * 2, 0.08, length),
                   rotation=(0, angle, 0))

            # Arcenes: AHORA sí en los bordes (el original los ponía los dos
            # encima del centro porque no usaba la variable `side`).
            for side in (-1, 1):
                Entity(parent=roads, model="cube",
                       color=color.rgb32(225, 225, 225),
                       position=mid + right * (side * (half - 0.35)) + Vec3(0, 0.06, 0),
                       scale=(0.45, 0.08, length),
                       rotation=(0, angle, 0))

            # Línea central discontinua de verdad, no una barra maciza.
            dashes = max(1, int(length / 14))
            direction = (p2 - p1).normalized()
            for i in range(dashes):
                t = (i + 0.5) / dashes
                Entity(parent=roads, model="cube",
                       color=color.rgb32(240, 205, 40),
                       position=p1 + direction * (length * t) + Vec3(0, 0.07, 0),
                       scale=(0.3, 0.08, 6),
                       rotation=(0, angle, 0))

        roads.combine(auto_destroy=True)

    # ------------------------------------------------------------------
    def _build_cities(self) -> None:
        rng = random.Random(20240619)

        for city in self.content.city_list():
            pos = Vec3(city.x, 0, city.z)
            base = color.rgb(*city.color)
            scale = city.size

            # Suelo urbano
            Entity(parent=self.root, model="plane",
                   color=color.rgb32(108, 108, 112),
                   position=pos + Vec3(0, 0.06, 0),
                   scale=(62 * scale, 1, 62 * scale))

            # Zona de carga/descarga
            Entity(parent=self.root, model="plane",
                   color=color.rgb32(40, 190, 90),
                   position=pos + Vec3(0, 0.12, 0),
                   scale=(2 * self.config.world.delivery_radius * 0.7, 1,
                          2 * self.config.world.delivery_radius * 0.7))

            # Edificios: se fusionan en una sola malla por ciudad.
            block = Entity(parent=self.root, name=f"city_{city.id}")
            layouts = [
                (-13, -13, 10, 8, 8), (13, -13, 15, 8, 8),
                (-13, 13, 19, 8, 8), (13, 13, 12, 8, 8),
                (0, -20, 24, 10, 10), (-7, 7, 8, 6, 6),
                (7, -7, 9, 6, 6), (20, 0, 14, 7, 7),
                (-20, 0, 11, 7, 7),
            ]
            for ox, oz, h, sx, sz in layouts:
                ox, oz = ox * scale, oz * scale
                h = h * scale * rng.uniform(0.85, 1.2)
                shade = rng.uniform(0.75, 1.05)
                wall = color.rgb(
                    min(1.0, city.color[0] * shade),
                    min(1.0, city.color[1] * shade),
                    min(1.0, city.color[2] * shade),
                )
                Entity(parent=block, model="cube", color=wall,
                       position=pos + Vec3(ox, h / 2, oz),
                       scale=(sx, h, sz))
                # Franja de ventanas en las cuatro caras
                for face, off in (((sx * 0.72, h * 0.55, 0.12), (0, 0, sz / 2 + 0.06)),
                                  ((0.12, h * 0.55, sz * 0.72), (sx / 2 + 0.06, 0, 0))):
                    for sign in (1, -1):
                        Entity(parent=block, model="cube",
                               color=color.rgb32(38, 48, 68),
                               position=pos + Vec3(ox, h / 2, oz)
                                        + Vec3(off[0] * sign, off[1], off[2] * sign),
                               scale=face)
            block.combine(auto_destroy=True)

            # Cartel con el nombre. Va suelto porque el texto no se puede fusionar.
            label = Text(text=city.name, parent=self.root,
                         position=pos + Vec3(0, 34 * scale, 0),
                         color=color.white, scale=22, billboard=True)
            self.labels.append(label)

    # ------------------------------------------------------------------
    def _build_stations(self) -> None:
        """Gasolineras de carretera. En el original no existían: no había
        forma alguna de repostar y la partida moría sin remedio."""
        for st in self.content.stations.values():
            pos = Vec3(st.x, 0, st.z)

            Entity(parent=self.root, model="plane",
                   color=color.rgb32(120, 120, 125),
                   position=pos + Vec3(0, 0.08, 0), scale=(28, 1, 28))

            # Marquesina
            Entity(parent=self.root, model="cube",
                   color=color.rgb32(235, 235, 240),
                   position=pos + Vec3(0, 7.2, 0), scale=(18, 0.7, 12))
            for px, pz in ((-7.5, -4.5), (7.5, -4.5), (-7.5, 4.5), (7.5, 4.5)):
                Entity(parent=self.root, model=self._pole_model,
                       color=color.rgb32(200, 200, 205),
                       position=pos + Vec3(px, 3.6, pz), scale=(0.5, 7.2, 0.5))

            # Surtidores
            for px in (-3.0, 3.0):
                Entity(parent=self.root, model="cube",
                       color=color.rgb32(220, 80, 50),
                       position=pos + Vec3(px, 1.1, 0), scale=(1.2, 2.2, 2.0))

            # Tienda
            Entity(parent=self.root, model="cube",
                   color=color.rgb32(230, 225, 210),
                   position=pos + Vec3(0, 2.0, 9.0), scale=(12, 4, 5))

            label = Text(text=f"{st.name}  ${st.fuel_price:.1f}/L",
                         parent=self.root,
                         position=pos + Vec3(0, 11, 0),
                         color=color.rgb32(255, 220, 120),
                         scale=14, billboard=True)
            self.labels.append(label)

    # ------------------------------------------------------------------
    def _build_vegetation(self) -> None:
        """
        Vegetación fusionada. El original creaba 2 Entity por árbol (~540
        objetos, ~540 llamadas de dibujado). Aquí acaban en 2 mallas.
        """
        cfg = self.config.world
        rng = random.Random(cfg.tree_seed)

        trunks = Entity(parent=self.root, name="trunks")
        canopies = Entity(parent=self.root, name="canopies")

        # Puntos a evitar: ciudades, gasolineras y el trazado de las carreteras.
        avoid = [(c.x, c.z, cfg.city_clear_radius) for c in self.content.city_list()]
        avoid += [(s.x, s.z, 24.0) for s in self.content.stations.values()]

        from domain.roads import RoadNetwork
        roads = RoadNetwork(self.content, self.config.truck.road_half_width)

        placed = 0
        attempts = 0
        limit = cfg.tree_count * 6      # acotado: nunca un bucle abierto
        b = cfg.bounds - 20

        while placed < cfg.tree_count and attempts < limit:
            attempts += 1
            x = rng.uniform(-b, b)
            z = rng.uniform(-b, b)

            if any(dist2d(x, z, ax, az) < r for ax, az, r in avoid):
                continue
            if roads.distance_to_road(x, z) < 12.0:
                continue

            h = rng.uniform(4.5, 10.0)
            tw = rng.uniform(0.75, 1.35)

            Entity(parent=trunks, model=self._trunk_model,
                   color=color.rgb32(96, 62, 32),
                   position=(x, h * 0.3, z),
                   scale=(0.38 * tw, h * 0.6, 0.38 * tw))

            green = color.rgb32(
                rng.randint(28, 62),
                rng.randint(95, 145),
                rng.randint(24, 52))
            Entity(parent=canopies, model="sphere", color=green,
                   position=(x, h * 0.9, z),
                   scale=(tw * 2.9, tw * 2.6, tw * 2.9))
            placed += 1

        trunks.combine(auto_destroy=True)
        canopies.combine(auto_destroy=True)
        self.tree_count = placed

    # ------------------------------------------------------------------
    def _build_lighting(self) -> None:
        self.sun = DirectionalLight(parent=self.root, shadows=True,
                                    rotation=(45, -55, 0),
                                    color=color.rgb32(255, 250, 235))
        self.ambient = AmbientLight(parent=self.root,
                                    color=color.rgba32(150, 160, 190, 110))
