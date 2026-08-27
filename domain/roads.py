"""
Red de carreteras
=================
Lógica pura de la red: dónde están las carreteras y si el camión va por
encima de una.

En el original la carretera era pura decoración — conducir por asfalto o por
el pasto daba exactamente igual, así que la red de carreteras no servía para
nada jugable. Aquí es lo que decide velocidad, agarre y desgaste.
"""
from __future__ import annotations

from dataclasses import dataclass

from content.loader import Content
from core.mathutils import dist2d, point_segment_distance


@dataclass(frozen=True)
class RoadSegment:
    a_id: str
    b_id: str
    ax: float
    az: float
    bx: float
    bz: float

    @property
    def length(self) -> float:
        return dist2d(self.ax, self.az, self.bx, self.bz)

    @property
    def mid(self) -> tuple[float, float]:
        return ((self.ax + self.bx) / 2.0, (self.az + self.bz) / 2.0)


class RoadNetwork:
    def __init__(self, content: Content, half_width: float = 5.0):
        self.half_width = half_width
        self.segments: list[RoadSegment] = []
        for a_id, b_id in content.routes:
            a = content.city(a_id)
            b = content.city(b_id)
            self.segments.append(RoadSegment(a_id, b_id, a.x, a.z, b.x, b.z))

        # Dentro de una ciudad también se considera suelo firme: si no, entrar
        # a entregar penalizaría como si fueras campo a través. El radio cubre
        # toda la manzana urbanizada, no solo la plaza central.
        self._city_zones = [(c.x, c.z, 46.0 * c.size) for c in content.city_list()]
        self._city_zones += [(s.x, s.z, 16.0) for s in content.stations.values()]

    def distance_to_road(self, x: float, z: float) -> float:
        """Distancia al eje de la carretera más cercana."""
        if not self.segments:
            return 0.0
        return min(
            point_segment_distance(x, z, s.ax, s.az, s.bx, s.bz)
            for s in self.segments
        )

    def in_city_zone(self, x: float, z: float) -> bool:
        return any(dist2d(x, z, cx, cz) < r for cx, cz, r in self._city_zones)

    def is_on_road(self, x: float, z: float) -> bool:
        """True si el camión pisa asfalto (o está dentro de una ciudad)."""
        if self.in_city_zone(x, z):
            return True
        return self.distance_to_road(x, z) <= self.half_width
