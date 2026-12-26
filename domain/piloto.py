"""
Piloto automático
=================
Una red neuronal pequeña que maneja la tractomula. Nadie le escribió cómo
girar ni cuándo frenar: aprendió por neuroevolución (`ia/entrenar.py`).

El trabajo se reparte en dos:
  - **Por dónde ir** lo decide un algoritmo clásico: el camino más corto por
    las carreteras (Dijkstra).
  - **Cómo manejar** lo decide la red: mira 16 números (dónde está la vía más
    adelante, la velocidad, la carga, lo que falta…) y responde con dos, el
    volante y el pedal.

Aquí no hay ursina ni numpy: son 306 pesos y dos multiplicaciones, y corre en
una fracción de milisegundo.
"""
from __future__ import annotations

import heapq
import json
import math
from pathlib import Path

from core.mathutils import clamp, dist2d, point_segment_distance
from domain.truck_physics import Controls

PESOS = Path(__file__).resolve().parent.parent / "content" / "data" / "piloto.json"

ENTRADAS = 16
OCULTAS = 16
MIRADAS = (10.0, 25.0, 50.0, 90.0)     # metros por delante, sobre la vía
GIRO_POR_SEGUNDO = 4.0                 # lo más rápido que mueve el volante
LLEGADA = 25.0                         # a esta distancia ya se puede cargar o entregar


# ---------------------------------------------------------------------------
# Por dónde ir
# ---------------------------------------------------------------------------
def camino_mas_corto(roads, desde: str, hasta: str) -> list[str]:
    """Ciudades por las que hay que pasar, con la de salida y la de llegada."""
    vecinos: dict[str, list[tuple[str, float]]] = {}
    for s in roads.segments:
        vecinos.setdefault(s.a_id, []).append((s.b_id, s.length))
        vecinos.setdefault(s.b_id, []).append((s.a_id, s.length))
    cola = [(0.0, desde, [desde])]
    vistos = set()
    while cola:
        d, aqui, camino = heapq.heappop(cola)
        if aqui == hasta:
            return camino
        if aqui in vistos:
            continue
        vistos.add(aqui)
        for otro, largo in vecinos.get(aqui, ()):
            if otro not in vistos:
                heapq.heappush(cola, (d + largo, otro, camino + [otro]))
    return []


def trazar_ruta(content, roads, x: float, z: float, destino: str) -> list[tuple[float, float]]:
    """
    Puntos de la ruta desde donde está el camión hasta la ciudad de destino.
    El primero es la ciudad de la que viene, aunque ya la haya dejado atrás:
    la red necesita saber sobre qué carretera va, no solo hacia dónde.
    """
    fin = content.city(destino)
    if dist2d(x, z, fin.x, fin.z) < 46.0 * fin.size:
        # Ya está en la ciudad: solo falta arrimarse a la plaza.
        return [(x, z), (fin.x, fin.z)] if dist2d(x, z, fin.x, fin.z) > 1.0 else [(x, z - 1.0), (fin.x, fin.z)]

    def largo(ids):
        c = [content.city(i) for i in ids]
        return sum(dist2d(a.x, a.z, b.x, b.z) for a, b in zip(c, c[1:]))

    tramo = min(roads.segments, key=lambda s: point_segment_distance(x, z, s.ax, s.az, s.bx, s.bz), default=None)
    if tramo is None:
        return []
    opciones = []
    for sale, entra in ((tramo.a_id, tramo.b_id), (tramo.b_id, tramo.a_id)):
        camino = camino_mas_corto(roads, entra, destino)
        if camino:
            c = content.city(entra)
            opciones.append((dist2d(x, z, c.x, c.z) + largo(camino), [sale] + camino))
    # En una plaza se está sobre varias carreteras a la vez: vale salir por cualquiera.
    for c in content.city_list():
        if dist2d(x, z, c.x, c.z) < 46.0 * c.size:
            camino = camino_mas_corto(roads, c.id, destino)
            if len(camino) > 1:
                opciones.append((dist2d(x, z, c.x, c.z) * 0.5 + largo(camino), camino))
    if not opciones:
        return []
    return [(content.city(i).x, content.city(i).z) for i in min(opciones)[1]]


# ---------------------------------------------------------------------------
# Cómo manejar
# ---------------------------------------------------------------------------
class Seguimiento:
    """Por qué tramo de la ruta va el camión y cuánto le falta."""

    def __init__(self, puntos: list[tuple[float, float]]):
        self.puntos = puntos
        self.tramo = 0
        self.largos = [dist2d(*a, *b) for a, b in zip(puntos, puntos[1:])]

    def _proyecta(self, i: int, x: float, z: float) -> tuple[float, float]:
        """(metros recorridos del tramo, metros a la derecha del eje)."""
        (ax, az), (bx, bz) = self.puntos[i], self.puntos[i + 1]
        ux, uz = (bx - ax) / self.largos[i], (bz - az) / self.largos[i]
        return (x - ax) * ux + (z - az) * uz, (x - ax) * uz - (z - az) * ux

    def _lejos(self, i: int, x: float, z: float) -> float:
        return point_segment_distance(x, z, *self.puntos[i], *self.puntos[i + 1])

    def avanzar(self, x: float, z: float) -> tuple[float, float, float]:
        """(metros en el tramo, desvío a la derecha, metros que faltan)."""
        if self.tramo + 1 < len(self.largos):
            s, _ = self._proyecta(self.tramo, x, z)
            if s >= self.largos[self.tramo] or self._lejos(self.tramo + 1, x, z) < self._lejos(self.tramo, x, z):
                self.tramo += 1
        s, desvio = self._proyecta(self.tramo, x, z)
        s = clamp(s, 0.0, self.largos[self.tramo])
        return s, desvio, self.largos[self.tramo] - s + sum(self.largos[self.tramo + 1:])

    def punto(self, s: float, adelante: float) -> tuple[float, float]:
        """El punto de la ruta que está `adelante` metros más allá."""
        i, s = self.tramo, s + adelante
        while s > self.largos[i] and i + 1 < len(self.largos):
            s -= self.largos[i]
            i += 1
        k = min(1.0, s / self.largos[i])
        (ax, az), (bx, bz) = self.puntos[i], self.puntos[i + 1]
        return ax + (bx - ax) * k, az + (bz - az) * k


def mirar(ruta: Seguimiento, truck, mods, ciudad: tuple[float, float]) -> list[float]:
    """Los 16 números que ve la red. `ia/entrenar.py` calcula los mismos."""
    s, desvio, falta = ruta.avanzar(truck.x, truck.z)
    fx, fz = truck.forward
    ve = []
    for d in MIRADAS:
        px, pz = ruta.punto(s, d)
        dx, dz = px - truck.x, pz - truck.z
        ve += [clamp((dx * fz - dz * fx) / d, -2.0, 2.0), clamp((dx * fx + dz * fz) / d, -2.0, 2.0)]
    cx, cz = ciudad[0] - truck.x, ciudad[1] - truck.z
    cerca = clamp((100.0 - math.hypot(cx, cz)) / 40.0, 0.0, 1.0)
    ve += [
        clamp(desvio / 10.0, -2.0, 2.0),
        math.tanh(falta / 50.0),
        min(1.0, falta / 20.0),
        truck.speed / truck.effective_max_speed(mods),
        truck.speed / 35.0,
        mods.load_ratio,
        cerca * (cx * fz - cz * fx) / 40.0,
        cerca * (cx * fx + cz * fz) / 40.0,
    ]
    return ve


class Red:
    """16 entradas, 16 neuronas y 2 salidas, todas con tangente hiperbólica."""

    def __init__(self, pesos: list[float]):
        e, o = ENTRADAS, OCULTAS
        if len(pesos) != e * o + o + o * 2 + 2:
            raise ValueError(f"piloto.json trae {len(pesos)} pesos y no son los que tocan")
        self._capa1 = [pesos[i * e:(i + 1) * e] for i in range(o)]
        self._sesgo1 = pesos[e * o:e * o + o]
        k = e * o + o
        self._capa2 = [pesos[k:k + o], pesos[k + o:k + 2 * o]]
        self._sesgo2 = pesos[k + 2 * o:]
        self.neuronas = [0.0] * o        # lo último que pensó, para mostrarlo en el tablero

    @classmethod
    def cargar(cls, ruta: Path = PESOS) -> "Red":
        return cls(json.loads(ruta.read_text(encoding="utf-8"))["pesos"])

    def __call__(self, ve: list[float]) -> tuple[float, float]:
        h = self.neuronas = [math.tanh(b + sum(p * v for p, v in zip(fila, ve)))
             for fila, b in zip(self._capa1, self._sesgo1)]
        volante, pedal = (math.tanh(b + sum(p * v for p, v in zip(fila, h)))
                          for fila, b in zip(self._capa2, self._sesgo2))
        return volante, pedal


class Piloto:
    """Lleva el camión a una ciudad. Se le pregunta en cada cuadro qué hacer."""

    def __init__(self, content, roads, red: Red | None = None):
        self.content = content
        self.roads = roads
        self.red = red or Red.cargar()
        self.destino: str | None = None
        self.ruta: Seguimiento | None = None
        self._volante = 0.0
        self._quieto = 0.0
        self._atras = 0.0

    def ir_a(self, destino: str, x: float, z: float) -> bool:
        """Traza la ruta. Devuelve False si no hay carretera que llegue."""
        puntos = trazar_ruta(self.content, self.roads, x, z, destino)
        self.destino, self.ruta = destino, Seguimiento(puntos) if len(puntos) > 1 else None
        self._quieto = self._atras = 0.0
        return self.ruta is not None

    def manejar(self, dt: float, truck, mods, controls: Controls) -> None:
        """Escribe en `controls` lo que decide la red."""
        ciudad = min(self.content.city_list(), key=lambda c: dist2d(truck.x, truck.z, c.x, c.z))
        volante, pedal = self.red(mirar(self.ruta, truck, mods, (ciudad.x, ciudad.z)))

        # Si lleva un rato atascado (un árbol, un surtidor), retrocede un poco.
        self._quieto = self._quieto + dt if abs(truck.speed) < 0.6 else 0.0
        if self._quieto > 2.0:
            self._quieto, self._atras = 0.0, 1.6
        if self._atras > 0.0:
            self._atras -= dt
            volante, pedal = -volante, -1.0

        paso = GIRO_POR_SEGUNDO * dt
        self._volante += clamp(volante - self._volante, -paso, paso)
        controls.steer = self._volante
        controls.throttle = max(0.0, pedal)
        controls.brake = max(0.0, -pedal)
        controls.handbrake = False
