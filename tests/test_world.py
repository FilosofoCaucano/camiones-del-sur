"""
Pruebas del mundo 3D
====================
Construyen las mallas sin abrir ventana. Lo importante es que lo que se ve
coincida con lo que choca, y que el mundo siga siendo barato de armar.

    python -m pytest tests/test_world.py
"""
from __future__ import annotations

import math
import random
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

pytest.importorskip("ursina")

from config.settings import CONFIG
from content.loader import load_content
from core.mathutils import money
from domain.layout import build_layout
from world import buildings, nature
from world import palette as P
from world.mesh import MeshBuilder


def puntos(m: MeshBuilder):
    v = m.vertices
    return [(v[i], v[i + 1], v[i + 2]) for i in range(0, len(v), 3)]


@pytest.fixture(scope="module")
def game():
    from core.app import Game
    g = Game()
    g._setup_window(window_type="none")
    return g


# ----------------------------------------------------------------------
def test_la_plata_se_escribe_con_punto_de_miles():
    assert money(500) == "$500"
    assert money(2227) == "$2.227"
    assert money(-100) == "-$100"
    assert money(1234567.6) == "$1.234.568"


def test_las_caras_de_una_caja_miran_hacia_fuera():
    m = MeshBuilder()
    m.box(3, 1, -2, 2, 4, 6, P.BONE, bottom=True)
    centro = (3, 3, -2)
    assert m.triangle_count == 12
    for i, p in enumerate(puntos(m)):
        n = m.normals[i * 3:i * 3 + 3]
        assert math.isclose(sum(c * c for c in n), 1.0, abs_tol=1e-5)
        assert sum(n[k] * (p[k] - centro[k]) for k in range(3)) > 0


def test_los_marcos_se_pueden_anidar():
    """Una torre dentro de una iglesia girada tiene que girar con ella."""
    m = MeshBuilder()
    m.push(10, 0, 20, heading=90)
    m.push(0, 0, 5, heading=90)
    m.face(((0, 0, 1), (1, 0, 1), (0, 1, 1)), P.BONE)
    m.pop()
    m.pop()
    # Rumbo 90 lleva +Z a +X. Con otros 90, +Z queda en -Z.
    x, y, z = puntos(m)[0]
    assert (round(x, 4), round(y, 4), round(z, 4)) == (15.0, 0.0, 19.0)


@pytest.mark.parametrize("w,d", [(12, 10), (8, 8), (7, 7)])
def test_las_casas_no_se_salen_de_su_huella(w, d):
    """Si la pared se dibuja más afuera de lo que choca, el camión la atraviesa."""
    for dibuja in (lambda m, r: buildings.house(m, w, d, 1, P.TEAL, r),
                   lambda m, r: buildings.house(m, w, d, 2, P.TEAL, r),
                   lambda m, r: buildings.church(m, w, d, P.TEAL, r),
                   lambda m, r: buildings.block(m, w, d, 20, P.TEAL, r)):
        m = MeshBuilder()
        dibuja(m, random.Random(3))
        abajo = [p for p in puntos(m) if p[1] < 2.0]
        assert abajo
        assert max(abs(p[0]) for p in abajo) <= w / 2 + 0.2
        assert max(abs(p[2]) for p in abajo) <= d / 2 + 0.2


def test_cada_arbol_se_dibuja_donde_choca():
    layout = build_layout(load_content(), CONFIG)
    rng = random.Random(1)
    for t in layout.trees[:80]:
        for tipo in ("leafy", "pine", "palm"):
            m = MeshBuilder()
            nature.draw_tree(m, t, tipo, rng)
            tronco = [p for p in puntos(m) if p[1] < 0.01]
            assert all(math.hypot(p[0] - t.x, p[2] - t.z) <= t.trunk_radius + 1e-3 for p in tronco)


# ----------------------------------------------------------------------
def test_el_mundo_es_barato_de_armar(game):
    """Tardaba 27 segundos y 300.000 triángulos; no debe volver a crecer."""
    antes = time.perf_counter()
    mundo = game.get_world()
    assert time.perf_counter() - antes < 12.0
    assert mundo.triangle_count < 180_000
    assert mundo.tree_count == CONFIG.world.tree_count
    assert mundo.crop_count > 5
    assert game.get_world() is mundo, "el mundo se construye una sola vez"


def test_los_carteles_no_estorban_en_la_via(game):
    mundo = game.get_world()
    ancho = CONFIG.truck.road_half_width
    carteles = [e for e in mundo.labels if e.y == 0]
    assert len(carteles) == 2 * len(game.content.routes)
    for c in carteles:
        assert mundo.roads.distance_to_road(c.x, c.z) >= ancho + 2.0


def test_los_nombres_del_minimapa_caben_en_el_recuadro(game):
    from core.context import create_context
    from ui import theme
    from ui.hud import HUD

    hud = HUD(create_context(game.config, game.content, game.bus))
    try:
        for city, (x, y) in zip(game.content.city_list(), hud._label_spots(game.content)):
            w = theme.text_width(city.name, theme.BOLD, 0.74) / 2
            assert 0 < x - w and x + w < hud.mm_s
            assert -hud.mm_s < y < 0
    finally:
        hud.destroy()


@pytest.mark.parametrize("sea,eje", [("north", 2), ("west", 0)])
def test_el_mar_queda_del_lado_que_dice_el_mapa(sea, eje):
    m = MeshBuilder()
    nature.draw_sea(m, 646, random.Random(1), sea)
    assert max(p[eje] for p in puntos(m)) <= -640
    alto = MeshBuilder()
    nature.draw_mountains(alto, 646, random.Random(1), sea)
    otro = 2 - eje
    frente = [p for p in puntos(alto) if p[eje] < -700 and abs(p[otro]) < 500]
    assert all(p[1] < 1 for p in frente), "hay montañas en el mar"


def test_se_puede_cambiar_de_mapa(game):
    """El menú cambia de Colombia al Valle, y la partida guardada recuerda cuál era."""
    from core.context import create_context

    colombia = game.get_world()
    try:
        game.use_map("valle")
        valle = game.get_world()
        assert valle is not colombia and valle.triangle_count < 180_000
        assert [c.name for c in game.content.city_list()][0] == "Tuluá"
        game.saves.path = game.saves.path.with_name("prueba_mapa.json")
        assert game.saves.save(create_context(game.config, game.content, game.bus))
        assert game.saves.map() == "valle"
    finally:
        game.saves.delete()
        game.use_map("colombia")
