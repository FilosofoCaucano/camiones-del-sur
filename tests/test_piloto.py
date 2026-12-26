"""
Pruebas del piloto automático y de su escuela
=============================================
    python -m pytest tests/test_piloto.py
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import CONFIG
from content.loader import MAPAS, load_content
from domain.piloto import (ENTRADAS, MIRADAS, Red, Seguimiento, camino_mas_corto, mirar,
                           trazar_ruta)
from domain.roads import RoadNetwork
from domain.truck_physics import Controls, TruckModifiers, TruckPhysics
from ia.examen import viaje


@pytest.mark.parametrize("mapa", MAPAS)
def test_hay_camino_entre_todas_las_ciudades(mapa):
    c = load_content(mapa)
    vias = RoadNetwork(c)
    pares = {frozenset(r) for r in c.routes}
    for a in c.cities:
        for b in c.cities:
            camino = camino_mas_corto(vias, a, b)
            assert camino[0] == a and camino[-1] == b
            assert all(frozenset(p) in pares for p in zip(camino, camino[1:]))


def test_la_ruta_es_la_mas_corta():
    c = load_content("colombia")
    assert camino_mas_corto(RoadNetwork(c), "cali", "barranquilla") == ["cali", "medellin", "barranquilla"]


def test_en_mitad_de_la_via_no_se_devuelve_sin_necesidad():
    """De Tuluá a Bugalagrande, a mitad de camino, la ruta sigue hacia adelante."""
    c = load_content("valle")
    puntos = trazar_ruta(c, RoadNetwork(c), 75, 0, "bugalagrande")
    assert puntos == [(62.0, 330.0), (88.0, -330.0)]


def test_la_red_ve_igual_a_la_derecha_que_a_la_izquierda():
    """El desvío y los puntos de adelante cambian de signo al otro lado de la vía."""
    truck, mods = TruckPhysics(CONFIG.truck), TruckModifiers()
    ve = {}
    for lado in (-3.0, 3.0):
        truck.place_at(lado, 100.0)
        ve[lado] = mirar(Seguimiento([(0.0, 0.0), (0.0, 400.0)]), truck, mods, (0.0, 900.0))
    assert len(ve[3.0]) == ENTRADAS
    for i in (*range(0, 2 * len(MIRADAS), 2), 8):
        assert ve[3.0][i] == pytest.approx(-ve[-3.0][i]) != 0


def test_la_red_no_acepta_pesos_de_otro_tamano():
    with pytest.raises(ValueError):
        Red([0.0] * 10)


@pytest.mark.parametrize("mapa", MAPAS)
@pytest.mark.parametrize("semilla", range(1, 7))
def test_entrega_a_tiempo_y_sin_dañar_el_camion(mapa, semilla):
    """Encargos completos, con choques, daño y reloj de verdad."""
    r = viaje(mapa, semilla)
    assert r["entrega"] and r["a_tiempo"], r["sitio"]
    assert r["estado"] > 75


def test_la_escuela_tiene_la_misma_fisica_que_el_juego():
    """Si alguien cambia TruckPhysics, la red estaría aprendiendo a manejar otro camión."""
    np = pytest.importorskip("numpy")
    from ia.entrenar import limites, paso_fisico

    rng = random.Random(5)
    for _ in range(300):
        carga, motor, frenos, asfalto = rng.random(), rng.choice([0, 6]), rng.choice([0, 8]), rng.random() < 0.7
        mods = TruckModifiers(load_ratio=carga, on_road=asfalto, engine_bonus=motor, brake_bonus=frenos)
        truck = TruckPhysics(CONFIG.truck, x=3.0, z=-2.0, heading=rng.uniform(0, 360))
        truck.speed = rng.uniform(-10, 36)
        pedal, volante = rng.uniform(-1, 1), rng.uniform(-1, 1)
        antes = [np.array([v]) for v in (truck.x, truck.z, math.radians(truck.heading), truck.speed)]
        top, acel, freno, giro = limites(*(np.array([v]) for v in (carga, motor, frenos, asfalto)))
        x, z, _, v = paso_fisico(*antes, np.array([max(0, pedal)]), np.array([max(0, -pedal)]), np.array([volante]),
                                 top, acel, freno, giro, 0.1)
        truck.step(0.1, Controls(throttle=max(0, pedal), brake=max(0, -pedal), steer=volante), mods)
        assert (x[0], z[0], v[0]) == pytest.approx((truck.x, truck.z, truck.speed), abs=1e-6)
