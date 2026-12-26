"""
Construcción del mundo 3D
=========================
Terreno, carreteras, pueblos, gasolineras, vegetación y horizonte.

Dónde va cada cosa sólida lo decide `domain/layout.py`, el mismo trazado que
usan las colisiones. Aquí solo se dibuja:

  - `mesh.py`       escribe las caras en una sola malla
  - `shader.py`     la luz del sol y la bruma
  - `buildings.py`  casas, iglesias, edificios y gasolineras
  - `nature.py`     árboles, cultivos, montañas, mar y cielo

El mundo entero son unas pocas mallas: el original creaba un objeto por pieza
y una esfera de miles de caras por árbol, y tardaba casi un minuto en armarse.
"""
from __future__ import annotations

import math
import random
from types import SimpleNamespace

from ursina import Entity, Text, Vec3, color

from config.settings import GameConfig
from content.loader import Content
from core.mathutils import dist2d, point_segment_distance
from domain.roads import RoadNetwork
from ui import theme
from world import buildings, nature
from world import palette as P
from world.camera_rig import set_lens
from world.mesh import MeshBuilder
from world.shader import SUN, flat_shader

PLAZA = 22.0          # radio de la plaza donde se carga y se entrega


class WorldBuilder:
    """Crea la escenografía. Todo cuelga de `self.root` para poder destruirla de golpe."""

    def __init__(self, content: Content, config: GameConfig, layout=None):
        self.content = content
        self.config = config
        # El trazado viene de fuera (domain/layout.py) para que dibujo y
        # colisiones usen exactamente las mismas posiciones.
        if layout is None:
            from domain.layout import build_layout
            layout = build_layout(content, config)
        self.layout = layout
        self.roads = RoadNetwork(content, config.truck.road_half_width)
        self.rng = random.Random(config.world.tree_seed + 7)

        self.root = Entity(name="world_root")
        self.labels: list[Entity] = []

        # Con el plano cercano en 0,1 las rayas de la vía parpadeaban a lo lejos.
        set_lens(clip_plane_near=0.5, clip_plane_far=4200)

        self.ground = MeshBuilder()      # suelo, carreteras y horizonte
        self.solid = MeshBuilder()       # lo que se levanta del suelo
        self.shadow = MeshBuilder()      # sombras planas

        self._build_sky()
        self._build_terrain()
        self._build_roads()
        self._build_cities()
        self._build_stations()
        self._build_vegetation()
        self._build_crops()

        self.ground.build(self.root, "ground")
        self.solid.build(self.root, "solid")
        sombras = self.shadow.build(self.root, "shadows", shader=flat_shader)
        sombras.setDepthWrite(False)
        sombras.setDepthOffset(2)

        self._build_beacon()

    def destroy(self) -> None:
        from ursina import destroy
        destroy(self.root)

    @property
    def triangle_count(self) -> int:
        return (self.ground.triangle_count + self.solid.triangle_count
                + self.shadow.triangle_count)

    # ------------------------------------------------------------------
    # Cielo y suelo
    # ------------------------------------------------------------------
    def _build_sky(self) -> None:
        cielo = MeshBuilder()
        nature.draw_sky(cielo, 3600.0)
        self.sky = cielo.build(self.root, "sky", shader=flat_shader, double_sided=True)
        self.sky.setBin("background", 0)
        self.sky.setDepthWrite(False)

        nubes = MeshBuilder()
        nature.draw_clouds(nubes, self.rng)
        self.clouds = nubes.build(self.root, "clouds")

    def _build_terrain(self) -> None:
        """Pasto en triángulos grandes, cada uno de un verde un poco distinto."""
        b = self.config.world.bounds + 6
        n = 34
        paso = 2 * b / n
        rng = self.rng
        mar = self.content.sea
        nodos = []
        for i in range(n + 1):
            fila = []
            for j in range(n + 1):
                borde = i in (0, n) or j in (0, n)
                dx = 0.0 if borde else rng.uniform(-0.30, 0.30) * paso
                dz = 0.0 if borde else rng.uniform(-0.30, 0.30) * paso
                fila.append((-b + i * paso + dx, -b + j * paso + dz))
            nodos.append(fila)

        def verde(x, z):
            v = (math.sin(x * 0.0121 + 1.3) + math.sin(z * 0.0143 - 0.7)
                 + math.sin((x + z) * 0.0087)) / 3.0
            base = P.mix(P.GRASS[0], P.GRASS[3] if v > 0 else P.GRASS[2], abs(v))
            costa = max(0.0, min(1.0, (-(z if mar == "north" else x) - 470) / 170))
            return P.shade(P.mix(base, P.SAND, costa * 0.75), rng.uniform(0.955, 1.045))

        for i in range(n):
            for j in range(n):
                a, c, d, e = nodos[i][j], nodos[i + 1][j], nodos[i + 1][j + 1], nodos[i][j + 1]
                for tri in ((a, c, d), (a, d, e)):
                    x = sum(p[0] for p in tri) / 3
                    z = sum(p[1] for p in tri) / 3
                    self.ground.flat(tri, 0.0, verde(x, z))

        nature.draw_mountains(self.ground, b, rng, mar)
        nature.draw_sea(self.ground, b, rng, mar)

    # ------------------------------------------------------------------
    # Carreteras
    # ------------------------------------------------------------------
    def _strip(self, x0, z0, x1, z1, ancho, y, tono) -> None:
        """Franja recta en el suelo."""
        largo = math.hypot(x1 - x0, z1 - z0)
        if largo < 1e-6:
            return
        px, pz = (z1 - z0) / largo * ancho / 2, -(x1 - x0) / largo * ancho / 2
        self.ground.flat(((x0 - px, z0 - pz), (x0 + px, z0 + pz),
                          (x1 + px, z1 + pz), (x1 - px, z1 - pz)), y, tono)

    def _build_roads(self) -> None:
        half = self.config.truck.road_half_width
        segs = self.roads.segments
        rng = self.rng

        def pisa_otra(x, z, propia, margen) -> bool:
            """Las rayas se cortan donde se junta otra carretera."""
            return any(s is not propia
                       and point_segment_distance(x, z, s.ax, s.az, s.bx, s.bz) < margen
                       for s in segs)

        for s in segs:
            ux, uz = (s.bx - s.ax) / s.length, (s.bz - s.az) / s.length
            rx, rz = uz, -ux                        # derecha del sentido de avance
            ini, fin = PLAZA - 1.5, s.length - PLAZA + 1.5

            # Berma de tierra y asfalto, por tramos con tonos apenas distintos.
            tramo = 26.0
            n = max(1, int((fin - ini) / tramo))
            for i in range(n):
                a = ini + (fin - ini) * i / n
                b = ini + (fin - ini) * (i + 1) / n
                pa = (s.ax + ux * a, s.az + uz * a)
                pb = (s.ax + ux * b, s.az + uz * b)
                self._strip(*pa, *pb, half * 2 + 4.6, 0.06,
                            P.shade(P.DIRT, rng.uniform(0.96, 1.04)))
                self._strip(*pa, *pb, half * 2, 0.12,
                            P.shade(P.ASPHALT, rng.uniform(0.96, 1.05)))

            # Rayas de borde
            paso = 6.0
            for lado in (-1, 1):
                k = lado * (half - 0.45)
                d = ini
                while d < fin - 0.1:
                    e = min(fin, d + paso)
                    xm = s.ax + ux * (d + e) / 2 + rx * k
                    zm = s.az + uz * (d + e) / 2 + rz * k
                    if not pisa_otra(xm, zm, s, half + 0.6):
                        self._strip(s.ax + ux * d + rx * k, s.az + uz * d + rz * k,
                                    s.ax + ux * e + rx * k, s.az + uz * e + rz * k,
                                    0.34, 0.20, P.LINE_WHITE)
                    d = e

            # Raya central discontinua
            d = ini + 4
            while d + 6 < fin:
                xm, zm = s.ax + ux * (d + 3), s.az + uz * (d + 3)
                if not pisa_otra(xm, zm, s, half):
                    self._strip(s.ax + ux * d, s.az + uz * d,
                                s.ax + ux * (d + 6), s.az + uz * (d + 6),
                                0.32, 0.20, P.LINE_YELLOW)
                d += 14

            # Mojones: dan la sensación de velocidad.
            d = 58.0
            while d < s.length - 58.0:
                for lado in (-1, 1):
                    k = lado * (half + 1.5)
                    x, z = s.ax + ux * d + rx * k, s.az + uz * d + rz * k
                    if not pisa_otra(x, z, s, half + 2.0):
                        self.solid.box(x, 0, z, 0.32, 1.0, 0.32, P.LINE_WHITE)
                        self.solid.box(x, 0.62, z, 0.36, 0.20, 0.36, P.RED_TILE)
                d += 24.0

            self._road_sign(s.a_id, s.b_id, s.ax, s.az, ux, uz, s.length)
            self._road_sign(s.b_id, s.a_id, s.bx, s.bz, -ux, -uz, s.length)

    def _road_sign(self, desde, hacia, x, z, ux, uz, largo) -> None:
        """Cartel verde a la salida de cada ciudad, del lado por el que se conduce."""
        d = 46.0 * self.content.city(desde).size + 12.0
        k = self.config.truck.road_half_width + 4.4
        px, pz = x + ux * d + uz * k, z + uz * d - ux * k
        if self.roads.distance_to_road(px, pz) < self.config.truck.road_half_width + 2.8:
            # Otra carretera sale casi igual: se corre hasta donde ya se separan.
            for extra in range(6, 90, 6):
                px = x + ux * (d + extra) + uz * k
                pz = z + uz * (d + extra) - ux * k
                if self.roads.distance_to_road(px, pz) >= self.config.truck.road_half_width + 2.8:
                    break
        rumbo = math.degrees(math.atan2(-ux, -uz))      # mira a quien sale de la ciudad
        nombre = self.content.city(hacia).name
        ancho = max(7.0, 1.6 + len(nombre) * 0.86)
        m = self.solid
        m.push(px, 0, pz, heading=rumbo)
        for u in (-ancho * 0.32, ancho * 0.32):
            m.box(u, 0, -0.16, 0.24, 5.9, 0.24, P.STEEL)
        m.box(0, 3.3, 0, ancho, 2.7, 0.18, (24, 104, 74), bottom=True)
        m.on_wall("front", 0.09, 0, 3.42, ancho - 0.24, 2.46, P.LINE_WHITE, out=0.02)
        m.on_wall("front", 0.09, 0, 3.52, ancho - 0.44, 2.26, (24, 104, 74), out=0.05)
        m.pop()
        self._shadow_box(px, pz, ancho, 0.2, 6.0, rumbo, desde=3.3)

        cartel = Entity(parent=self.root, position=(px, 0, pz), rotation_y=rumbo + 180)
        Text(parent=cartel, text=nombre, font=theme.BOLD, origin=(0, 0),
             position=(0, 5.05, -0.16), scale=46, color=color.white)
        Text(parent=cartel, text=f"{largo:.0f} m", font=theme.REGULAR, origin=(0, 0),
             position=(0, 4.02, -0.16), scale=30, color=color.rgb32(*P.GOLD))
        self.labels.append(cartel)

    # ------------------------------------------------------------------
    # Pueblos
    # ------------------------------------------------------------------
    def _build_cities(self) -> None:
        por_ciudad: dict[str, list] = {}
        for b in self.layout.buildings:
            por_ciudad.setdefault(b.city_id, []).append(b)

        for city in self.content.city_list():
            acento = tuple(c * 255 for c in city.color)
            self._city_ground(city, acento)

            casas = por_ciudad.get(city.id, [])
            capital = "shop" in city.services
            # La iglesia ocupa la huella más grande que quede hacia la plaza.
            iglesia = max(casas, key=lambda b: (b.width * b.depth, b.height), default=None)
            for b in casas:
                self._place_building(b, city, acento, b is iglesia, capital)

            self._bunting(city, acento)
            self._city_label(city, acento)

    def _city_ground(self, city, acento) -> None:
        """Adoquín alrededor y plaza redonda en el centro."""
        m, rng = self.ground, self.rng
        lado = 46.0 * city.size
        n = 12
        paso = 2 * lado / n
        for i in range(n):
            for j in range(n):
                # Esquinas cortadas, para que no sea un cuadrado perfecto.
                if (i in (0, n - 1)) and (j in (0, n - 1)):
                    continue
                x, z = city.x - lado + i * paso, city.z - lado + j * paso
                m.flat(((x, z), (x + paso, z), (x + paso, z + paso), (x, z + paso)), 0.09,
                       P.shade(rng.choice(P.STONE), rng.uniform(0.97, 1.03)))

        gajos = 32
        for r0, r1, y, tono in ((0.0, PLAZA, 0.22, (222, 210, 182)),
                                (PLAZA - 1.5, PLAZA - 0.5, 0.26, P.GOLD),
                                (PLAZA - 4.0, PLAZA - 3.4, 0.26, acento)):
            for i in range(gajos):
                a, b = i * math.tau / gajos, (i + 1) * math.tau / gajos
                pts = [(city.x + r1 * math.cos(a), city.z + r1 * math.sin(a)),
                       (city.x + r1 * math.cos(b), city.z + r1 * math.sin(b))]
                if r0 > 0:
                    pts += [(city.x + r0 * math.cos(b), city.z + r0 * math.sin(b)),
                            (city.x + r0 * math.cos(a), city.z + r0 * math.sin(a))]
                else:
                    pts.append((city.x, city.z))
                m.flat(pts, y, P.shade(tono, 1.0 if r0 else rng.uniform(0.97, 1.03)))
        # Estrella de ocho puntas en el piso
        for i in range(8):
            a = i * math.tau / 8
            largo = PLAZA * (0.60 if i % 2 == 0 else 0.42)
            punta = (city.x + largo * math.cos(a), city.z + largo * math.sin(a))
            for giro in (-1, 1):
                b = a + giro * math.tau / 16
                m.flat(((city.x, city.z), punta,
                        (city.x + PLAZA * 0.20 * math.cos(b), city.z + PLAZA * 0.20 * math.sin(b))),
                       0.26, P.shade(acento, 1.10 if giro > 0 else 0.92))

    def _place_building(self, b, city, acento, iglesia, capital) -> None:
        # La fachada mira hacia la plaza.
        dx, dz = city.x - b.x, city.z - b.z
        if abs(dx) > abs(dz):
            rumbo, w, d = (90 if dx > 0 else 270), b.depth, b.width
        else:
            rumbo, w, d = (0 if dz > 0 else 180), b.width, b.depth

        rng = random.Random(int(b.x * 13 + b.z * 7) & 0xFFFF)
        m = self.solid
        m.push(b.x, 0, b.z, heading=rumbo)
        if iglesia:
            buildings.church(m, w, d, acento, rng)
            alto = 15.0
        elif capital and b.height > 12.5:
            buildings.block(m, w, d, b.height, acento, rng)
            alto = max(3, int(b.height / 3.6)) * 3.6 + 1.0
        else:
            pisos = 2 if b.height > 9.5 else 1
            buildings.house(m, w, d, pisos, acento, rng)
            alto = buildings.FLOOR * pisos + 1.8
        m.pop()
        self._shadow_box(b.x, b.z, b.width, b.depth, alto)

    def _bunting(self, city, acento) -> None:
        """Festones de banderines sobre la plaza, más altos que la cámara."""
        colores = [acento, P.GOLD, P.RED_TILE, P.TEAL, P.BLUE, (236, 110, 150)]
        r, alto, m = 27.0 * city.size + 1.5, 13.6, self.solid
        nudos = 8
        k = 0
        for i in range(nudos):
            a, b = (i + 0.5) * math.tau / nudos, (i + 3.5) * math.tau / nudos
            if i % 2:
                continue
            x0, z0 = city.x + r * math.cos(a), city.z + r * math.sin(a)
            x1, z1 = city.x + r * math.cos(b), city.z + r * math.sin(b)
            largo = math.hypot(x1 - x0, z1 - z0)
            ux, uz = (x1 - x0) / largo, (z1 - z0) / largo
            n = int(largo / 1.7)
            for j in range(n):
                t = (j + 0.5) / n
                y = alto - 2.0 * math.sin(math.pi * t) * 0.8
                x, z = x0 + ux * largo * t, z0 + uz * largo * t
                pts = [(x - ux * 0.6, y, z - uz * 0.6), (x + ux * 0.6, y, z + uz * 0.6),
                       (x, y - 1.25, z)]
                tono = colores[k % len(colores)]
                k += 1
                m.face(pts, tono, (x - uz, y - 0.4, z + ux))
                m.face(pts, tono, (x + uz, y - 0.4, z - ux))
            for (x, z) in ((x0, z0), (x1, z1)):
                m.prism(x, z, 0, alto + 0.3, 0.16, 0.12, 5, P.WOOD)

    def _city_label(self, city, acento) -> None:
        ancla = Entity(parent=self.root, position=(city.x, 31 * city.size + 4, city.z),
                       billboard=True, scale=18)
        theme.tag(ancla, city.name, acento)
        self.labels.append(ancla)

    # ------------------------------------------------------------------
    # Gasolineras
    # ------------------------------------------------------------------
    def _build_stations(self) -> None:
        for st in self.content.stations.values():
            m, rng = self.ground, self.rng
            for i in range(6):
                for j in range(6):
                    x, z = st.x - 15 + i * 5, st.z - 15 + j * 5
                    m.flat(((x, z), (x + 5, z), (x + 5, z + 5), (x, z + 5)), 0.09,
                           P.shade((186, 184, 176), rng.uniform(0.96, 1.04)))
            piezas = [SimpleNamespace(x=p.x - st.x, z=p.z - st.z, width=p.width,
                                      depth=p.depth, kind=p.kind)
                      for p in self.layout.props if p.station_id == st.id]
            self.solid.push(st.x, 0, st.z)
            buildings.fuel_station(self.solid, piezas)
            self.solid.pop()
            self._shadow_box(st.x, st.z, 18.4, 12.4, 7.7, desde=6.8)
            self._shadow_box(st.x, st.z + 9.0, 12.0, 5.0, 5.0)

            ancla = Entity(parent=self.root, position=(st.x, 11.0, st.z),
                           billboard=True, scale=9)
            theme.tag(ancla, f"{st.name}  ${st.fuel_price:.1f}/L", P.RED_TILE)
            self.labels.append(ancla)

    # ------------------------------------------------------------------
    # Vegetación
    # ------------------------------------------------------------------
    def _build_vegetation(self) -> None:
        rng = self.rng
        for t in self.layout.trees:
            tipo = nature.kind_of_tree(t, rng)
            nature.draw_tree(self.solid, t, tipo, rng)
            self._shadow_round(t.x, t.z, nature.tree_shadow_radius(tipo, t),
                               t.height * (1.35 if tipo == "palm" else 0.78))
        self.tree_count = len(self.layout.trees)

        b = self.config.world.bounds - 8
        for i in range(620):
            x, z = rng.uniform(-b, b), rng.uniform(-b, b)
            if self._occupied(x, z, 9.0, 3.0):
                continue
            if i % 5 == 0:
                nature.draw_stone(self.solid, x, z, rng)
            elif i % 5 < 3:
                nature.draw_bush(self.solid, x, z, rng)
            else:
                nature.draw_flowers(self.solid, x, z, rng)

    def _build_crops(self) -> None:
        """Lotes sembrados cerca de las carreteras, que es donde se ven."""
        rng = self.rng
        puestos: list[tuple[float, float, float]] = []
        for s in self.roads.segments:
            ux, uz = (s.bx - s.ax) / s.length, (s.bz - s.az) / s.length
            rumbo = math.degrees(math.atan2(ux, uz))
            d = 82.0
            while d < s.length - 82.0:
                for lado in (-1, 1):
                    if rng.random() < 0.42:
                        continue
                    w, h = rng.uniform(22, 36), rng.uniform(26, 44)
                    k = lado * (self.config.truck.road_half_width + 9 + w / 2)
                    x, z = s.ax + ux * d + uz * k, s.az + uz * d - ux * k
                    r = math.hypot(w, h) / 2
                    if (self._occupied(x, z, w / 2 + 6, r)
                            or any(dist2d(x, z, px, pz) < r + pr for px, pz, pr in puestos)):
                        continue
                    puestos.append((x, z, r * 0.92))
                    nature.draw_crop(self.solid, x, z, w, h, rumbo, rng.choice(nature.CROPS), rng)
                d += rng.uniform(44, 62)
        self.crop_count = len(puestos)

    def _occupied(self, x, z, road_gap, radius) -> bool:
        """¿Hay carretera, pueblo o gasolinera ahí?"""
        if self.roads.distance_to_road(x, z) < road_gap:
            return True
        if any(dist2d(x, z, c.x, c.z) < 50 * c.size + radius for c in self.content.city_list()):
            return True
        return any(dist2d(x, z, s.x, s.z) < 22 + radius for s in self.content.stations.values())

    # ------------------------------------------------------------------
    # Sombras: polígonos planos en el suelo
    # ------------------------------------------------------------------
    _SHADOW = (18, 34, 74)

    def _shadow_box(self, x, z, w, d, alto, heading=0.0, desde=0.0) -> None:
        kx, kz = -SUN[0] / SUN[1], -SUN[2] / SUN[1]
        rad = math.radians(heading)
        s, c = math.sin(rad), math.cos(rad)
        base = []
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            lx, lz = a * w / 2, b * d / 2
            base.append((x + lx * c + lz * s, z + lz * c - lx * s))
        puntos = [(p[0] + kx * h, p[1] + kz * h) for h in (desde, alto) for p in base]
        self.shadow.flat(_convex_hull(puntos), 0.30, self._SHADOW, alpha=0.26)

    def _shadow_round(self, x, z, r, alto) -> None:
        kx, kz = -SUN[0] / SUN[1], -SUN[2] / SUN[1]
        cx, cz = x + kx * alto, z + kz * alto
        self.shadow.flat([(cx + r * math.cos(i * math.tau / 9), cz + r * math.sin(i * math.tau / 9))
                          for i in range(9)], 0.30, self._SHADOW, alpha=0.24)

    # ------------------------------------------------------------------
    # Columna de luz sobre el destino
    # ------------------------------------------------------------------
    def _build_beacon(self) -> None:
        m = MeshBuilder()
        lados, radio, alto = 20, PLAZA - 1.0, 95.0
        for i in range(lados):
            a, b = i * math.tau / lados, (i + 1) * math.tau / lados
            q = [(radio * math.cos(a), 0.3, radio * math.sin(a), 0.34),
                 (radio * math.cos(b), 0.3, radio * math.sin(b), 0.34),
                 (radio * math.cos(b), alto, radio * math.sin(b), 0.0),
                 (radio * math.cos(a), alto, radio * math.sin(a), 0.0)]
            for tri in ((0, 1, 2), (0, 2, 3)):
                for n in tri:
                    x, y, z, alfa = q[n]
                    m.vertices.extend((x, y, z))
                    m.normals.extend((0.0, 1.0, 0.0))
                    m.colors.extend((1.0, 1.0, 1.0, alfa))
        self.beacon = m.build(self.root, "beacon", shader=flat_shader, double_sided=True,
                              enabled=False)
        self.beacon.setDepthWrite(False)

    def set_target(self, position, loading: bool = True) -> None:
        """Señala dónde hay que ir. `None` apaga la señal."""
        self.beacon.enabled = position is not None
        if position is not None:
            self.beacon.position = Vec3(position[0], 0, position[2])
            self.beacon.color = (color.rgb32(120, 206, 255) if loading
                                 else color.rgb32(255, 204, 70))


# ----------------------------------------------------------------------
def _convex_hull(points):
    """Envolvente convexa (Andrew), en pares (x, z)."""
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cruz(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    mitades = []
    for orden in (pts, pts[::-1]):
        media = []
        for p in orden:
            while len(media) >= 2 and cruz(media[-2], media[-1], p) <= 0:
                media.pop()
            media.append(p)
        mitades.append(media[:-1])
    return mitades[0] + mitades[1]
