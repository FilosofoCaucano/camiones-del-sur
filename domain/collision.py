"""
Colisiones
==========
El camión deja de atravesar edificios, árboles y surtidores.

Sin ursina: se puede estrellar un camión contra un edificio en un test sin
abrir ventana.

Cómo funciona
-------------
1. **Obstáculos.** Cajas alineadas a los ejes para edificios y elementos de
   gasolinera (las ciudades no están rotadas, así que una caja les va bien) y
   círculos para los troncos de árbol. Aproximar un edificio de 10x10 con un
   círculo dejaría las esquinas fuera o los laterales de más.

2. **Fase amplia con rejilla.** Con ~500 obstáculos, comprobarlos todos cada
   frame son 500 pruebas por punto del camión. La rejilla uniforme reduce
   eso a la decena que hay en las celdas de al lado. Sin esto, las colisiones
   se comerían el frame en Python.

3. **El camión no es un punto.** Mide casi 18 metros con el remolque. Se
   representa con varios círculos repartidos a lo largo del eje: si fuese un
   solo círculo, podrías meter medio remolque dentro de un edificio.

4. **Resolución.** Se empuja al camión fuera del solape y se le quita
   velocidad según lo de frente que haya sido el impacto: rozar un muro en
   diagonal apenas frena, empotrarse de morro para el camión en seco.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from core.mathutils import clamp

CELL_SIZE = 32.0


@dataclass(frozen=True)
class BoxObstacle:
    """Caja alineada a los ejes. Para edificios y casetas."""
    x: float
    z: float
    half_w: float
    half_d: float
    kind: str = "building"

    @property
    def bound_radius(self) -> float:
        return math.hypot(self.half_w, self.half_d)


@dataclass(frozen=True)
class CircleObstacle:
    """Círculo. Para troncos y postes."""
    x: float
    z: float
    radius: float
    kind: str = "tree"

    @property
    def bound_radius(self) -> float:
        return self.radius


@dataclass
class Impact:
    """Resultado de resolver un frame de colisiones."""
    hit: bool = False
    kind: str = ""
    severity: float = 0.0        # 0..1, cuánto de frontal fue el golpe
    push_x: float = 0.0
    push_z: float = 0.0
    speed_before: float = 0.0


class CollisionWorld:
    def __init__(self, cell_size: float = CELL_SIZE):
        self.cell_size = cell_size
        self._grid: dict[tuple[int, int], list] = {}
        self.count = 0

    # ------------------------------------------------------------------
    # Construcción
    # ------------------------------------------------------------------
    def add(self, obstacle) -> None:
        """Registra el obstáculo en todas las celdas que toca."""
        r = obstacle.bound_radius
        cs = self.cell_size
        min_cx = int(math.floor((obstacle.x - r) / cs))
        max_cx = int(math.floor((obstacle.x + r) / cs))
        min_cz = int(math.floor((obstacle.z - r) / cs))
        max_cz = int(math.floor((obstacle.z + r) / cs))

        for cx in range(min_cx, max_cx + 1):
            for cz in range(min_cz, max_cz + 1):
                self._grid.setdefault((cx, cz), []).append(obstacle)
        self.count += 1

    def nearby(self, x: float, z: float, radius: float) -> list:
        """Obstáculos de las celdas que cubren el área pedida."""
        cs = self.cell_size
        min_cx = int(math.floor((x - radius) / cs))
        max_cx = int(math.floor((x + radius) / cs))
        min_cz = int(math.floor((z - radius) / cs))
        max_cz = int(math.floor((z + radius) / cs))

        out = []
        seen = set()
        for cx in range(min_cx, max_cx + 1):
            for cz in range(min_cz, max_cz + 1):
                for obs in self._grid.get((cx, cz), ()):
                    key = id(obs)
                    if key not in seen:
                        seen.add(key)
                        out.append(obs)
        return out

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------
    def penetration(self, px: float, pz: float, radius: float, obs):
        """
        Cuánto se solapa un círculo con un obstáculo.

        Devuelve (profundidad, nx, nz) con la normal de salida, o None si no
        se tocan.
        """
        if isinstance(obs, BoxObstacle):
            # Punto de la caja más cercano al centro del círculo.
            cx = clamp(px, obs.x - obs.half_w, obs.x + obs.half_w)
            cz = clamp(pz, obs.z - obs.half_d, obs.z + obs.half_d)
            dx, dz = px - cx, pz - cz
            d2 = dx * dx + dz * dz

            if d2 >= radius * radius:
                return None

            if d2 > 1e-9:
                d = math.sqrt(d2)
                return (radius - d, dx / d, dz / d)

            # El centro está DENTRO de la caja: se sale por la cara más cerca.
            left = px - (obs.x - obs.half_w)
            right = (obs.x + obs.half_w) - px
            back = pz - (obs.z - obs.half_d)
            front = (obs.z + obs.half_d) - pz
            menor = min(left, right, back, front)
            if menor == left:
                return (left + radius, -1.0, 0.0)
            if menor == right:
                return (right + radius, 1.0, 0.0)
            if menor == back:
                return (back + radius, 0.0, -1.0)
            return (front + radius, 0.0, 1.0)

        # Círculo contra círculo
        dx, dz = px - obs.x, pz - obs.z
        d2 = dx * dx + dz * dz
        suma = radius + obs.radius
        if d2 >= suma * suma:
            return None
        if d2 > 1e-9:
            d = math.sqrt(d2)
            return (suma - d, dx / d, dz / d)
        return (suma, 1.0, 0.0)

    # ------------------------------------------------------------------
    def resolve(self, truck, samples) -> Impact:
        """
        Saca al camión de cualquier obstáculo y le quita velocidad.

        `samples` son (offset a lo largo del camión, radio) en coordenadas
        locales; el camión se aproxima con esos círculos.
        """
        impact = Impact(speed_before=truck.speed)
        if self.count == 0:
            return impact

        fx, fz = truck.forward
        total_px = total_pz = 0.0
        peor = 0.0

        for offset, radius in samples:
            px = truck.x + fx * offset
            pz = truck.z + fz * offset

            for obs in self.nearby(px, pz, radius):
                pen = self.penetration(px, pz, radius, obs)
                if pen is None:
                    continue
                depth, nx, nz = pen
                total_px += nx * depth
                total_pz += nz * depth
                if depth > peor:
                    peor = depth
                    impact.kind = obs.kind
                impact.hit = True

        if not impact.hit:
            return impact

        # Empujar fuera. Se acota para que un solape enorme (por ejemplo tras
        # cargar una partida dentro de un muro) no lance el camión al espacio.
        max_push = 2.5
        largo = math.hypot(total_px, total_pz)
        if largo > max_push:
            total_px *= max_push / largo
            total_pz *= max_push / largo

        truck.x += total_px
        truck.z += total_pz
        impact.push_x = total_px
        impact.push_z = total_pz

        # Severidad: cuánto iba el camión CONTRA la normal de salida.
        if largo > 1e-6 and abs(truck.speed) > 0.1:
            nx, nz = total_px / largo, total_pz / largo
            # Producto escalar entre el avance y la normal; -1 = de frente.
            direccion = 1.0 if truck.speed >= 0 else -1.0
            frontal = -(fx * direccion * nx + fz * direccion * nz)
            frontal = clamp(frontal, 0.0, 1.0)
            velocidad = clamp(abs(truck.speed) / max(1.0, truck.config.max_speed),
                              0.0, 1.0)
            impact.severity = frontal * velocidad

            # Un golpe de refilón raspa; uno de frente para el camión.
            truck.speed *= (1.0 - 0.92 * frontal)
            if abs(truck.speed) < 0.4:
                truck.speed = 0.0

        return impact


# ---------------------------------------------------------------------------
def truck_samples(load_ratio: float = 0.0) -> list[tuple[float, float]]:
    """
    Círculos que aproximan al camión, en metros a lo largo de su eje.

    Positivo = hacia delante (la cabina está en +Z). El tractor va de ~0 a
    +4.7 y el remolque de ~-1 a -8.8, así que se reparten así.
    """
    return [
        (3.6, 1.30),     # morro
        (1.2, 1.35),     # cabina y eje motriz
        (-1.8, 1.30),    # enganche
        (-4.6, 1.35),    # centro del remolque
        (-7.6, 1.30),    # cola del remolque
    ]


def is_clear(world: CollisionWorld, x: float, z: float, heading: float) -> bool:
    """¿Cabe el camión ahí sin tocar nada?"""
    rad = math.radians(heading)
    fx, fz = math.sin(rad), math.cos(rad)
    for offset, radius in truck_samples():
        px, pz = x + fx * offset, z + fz * offset
        for obs in world.nearby(px, pz, radius):
            if world.penetration(px, pz, radius, obs) is not None:
                return False
    return True


def find_clear_spawn(world: CollisionWorld, x: float, z: float,
                     heading: float, max_radius: float = 60.0):
    """
    Busca el sitio libre más cercano para dejar el camión.

    Hace falta en dos casos reales: al empezar partida (el punto de salida
    podría caer contra un edificio) y al cargar una partida guardada con un
    trazado que ha cambiado desde entonces — sin esto, el camión aparecería
    empotrado en un muro y no habría forma de salir.

    Devuelve (x, z); si no encuentra nada, devuelve el punto original.
    """
    if is_clear(world, x, z, heading):
        return (x, z)

    for radio in (6.0, 12.0, 20.0, 30.0, 45.0, max_radius):
        for i in range(12):
            ang = math.radians(i * 30.0)
            cx = x + math.sin(ang) * radio
            cz = z + math.cos(ang) * radio
            if is_clear(world, cx, cz, heading):
                return (cx, cz)
    return (x, z)


def build_collision_world(layout, content, config) -> CollisionWorld:
    """Convierte el trazado del mundo en obstáculos sólidos."""
    world = CollisionWorld()

    for b in layout.buildings:
        world.add(BoxObstacle(b.x, b.z, b.width / 2, b.depth / 2, "building"))

    for t in layout.trees:
        # Solo el tronco es sólido: la copa es follaje y no debería frenar
        # un camión de 40 toneladas.
        world.add(CircleObstacle(t.x, t.z, max(0.45, t.trunk_radius * 1.6), "tree"))

    for p in layout.props:
        world.add(BoxObstacle(p.x, p.z, p.width / 2, p.depth / 2, p.kind))

    return world
