"""
Tests de la lógica de juego.

Corren en menos de un segundo y sin abrir ninguna ventana, porque la capa
domain/ no importa ursina. Con la estructura anterior esto era imposible:
importar main.py arrancaba OpenGL.

    python -m pytest tests/ -q
    python tests/test_domain.py      (sin pytest instalado)
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import GameConfig
from content.loader import load_content
from core.events import EventBus, Events
from domain.jobs import (NoJobAvailable, affordable_cargo, compute_payout,
                         create_job, create_job_offers)
from domain.state import GameState
from domain.truck_physics import Controls, TruckModifiers, TruckPhysics

CONTENT = load_content()
CONFIG = GameConfig()


def new_state() -> GameState:
    return GameState(CONFIG, CONTENT, EventBus())


# ---------------------------------------------------------------------------
# Contenido
# ---------------------------------------------------------------------------
def test_content_loads():
    assert len(CONTENT.cities) >= 2
    assert CONTENT.cargo
    assert CONTENT.upgrades
    # El bug histórico: si alguien vuelve a meter colores 0-255, el loader
    # tiene que quejarse en vez de dejar pasar valores fuera de rango.
    for city in CONTENT.city_list():
        assert all(0.0 <= c <= 1.0 for c in city.color), city.name


def test_hay_donde_repostar():
    """Regresión: en la versión original no existía NINGÚN punto de repostaje."""
    assert len(CONTENT.refuel_points()) > 0


# ---------------------------------------------------------------------------
# Física
# ---------------------------------------------------------------------------
def test_acelera_y_para():
    p = TruckPhysics(CONFIG.truck)
    mods = TruckModifiers()
    for _ in range(120):
        p.step(1 / 60, Controls(throttle=1.0), mods)
    assert p.speed > 10.0

    for _ in range(600):
        p.step(1 / 60, Controls(), mods)
    assert p.speed == 0.0


def test_la_carga_pesa_de_verdad():
    """Regresión: en el original `weight` no afectaba a la conducción."""
    vacio = TruckPhysics(CONFIG.truck)
    lleno = TruckPhysics(CONFIG.truck)
    for _ in range(120):
        vacio.step(1 / 60, Controls(throttle=1.0), TruckModifiers(load_ratio=0.0))
        lleno.step(1 / 60, Controls(throttle=1.0), TruckModifiers(load_ratio=1.0))
    assert lleno.speed < vacio.speed, "cargado debería acelerar menos"


def test_cargado_tarda_mas_en_frenar():
    vacio = TruckPhysics(CONFIG.truck)
    lleno = TruckPhysics(CONFIG.truck)
    vacio.speed = lleno.speed = 25.0
    for _ in range(30):
        vacio.step(1 / 60, Controls(brake=1.0), TruckModifiers(load_ratio=0.0))
        lleno.step(1 / 60, Controls(brake=1.0), TruckModifiers(load_ratio=1.0))
    assert lleno.speed > vacio.speed, "cargado debería quedarle más velocidad"


def test_fuera_del_asfalto_se_va_mas_lento():
    road = TruckPhysics(CONFIG.truck)
    field = TruckPhysics(CONFIG.truck)
    for _ in range(400):
        road.step(1 / 60, Controls(throttle=1.0), TruckModifiers(on_road=True))
        field.step(1 / 60, Controls(throttle=1.0), TruckModifiers(on_road=False))
    assert field.speed < road.speed


def test_sin_gasolina_no_hay_traccion():
    p = TruckPhysics(CONFIG.truck)
    p.speed = 20.0
    for _ in range(600):
        p.step(1 / 60, Controls(throttle=1.0), TruckModifiers(out_of_fuel=True))
    assert p.speed == 0.0, "sin gasolina el camión tiene que acabar parado"


def test_no_se_sale_del_mundo():
    """Regresión: antes se podía conducir infinitamente fuera del terreno."""
    p = TruckPhysics(CONFIG.truck, bounds=100.0)
    for _ in range(4000):
        p.step(1 / 60, Controls(throttle=1.0), TruckModifiers())
    assert abs(p.x) <= 100.0 and abs(p.z) <= 100.0


def test_marcha_atras_limitada():
    p = TruckPhysics(CONFIG.truck)
    for _ in range(600):
        p.step(1 / 60, Controls(brake=1.0), TruckModifiers())
    top = CONFIG.truck.max_speed * CONFIG.truck.reverse_ratio
    assert p.speed < 0
    assert abs(p.speed) <= top + 0.01


# ---------------------------------------------------------------------------
# Trabajos y economía
# ---------------------------------------------------------------------------
def test_create_job_no_se_cuelga_si_nada_cabe():
    """Regresión: el `while True` original colgaba el juego para siempre."""
    try:
        create_job(CONTENT, capacity=0.1, economy=CONFIG.economy, rng=random.Random(1))
    except NoJobAvailable as e:
        assert "cabe" in str(e)
    else:
        raise AssertionError("debería haber lanzado NoJobAvailable en vez de colgarse")


def test_job_sale_de_la_ciudad_pedida():
    """Regresión: antes cada trabajo teletransportaba al jugador."""
    job = create_job(CONTENT, 40, CONFIG.economy,
                     rng=random.Random(7), from_city="cali")
    assert job.start_city == "cali"
    assert job.end_city != "cali"


def test_ofertas_distintas():
    offers = create_job_offers(CONTENT, 40, CONFIG.economy,
                               count=3, rng=random.Random(3), from_city="bogota")
    assert len(offers) >= 1
    assert all(o.start_city == "bogota" for o in offers)


def test_el_bono_esta_acotado():
    """Regresión: el original pagaba hasta ~180% del premio."""
    job = create_job(CONTENT, 40, CONFIG.economy, rng=random.Random(5))
    job.timer = job.time_limit          # entrega instantánea, bono máximo
    total, _ = compute_payout(job, CONFIG.economy, condition_fraction=1.0)
    limite = job.reward * (1.0 + CONFIG.economy.max_time_bonus)
    assert total <= limite + 1, f"{total} supera el tope {limite}"


def test_entregar_tarde_paga_menos():
    job = create_job(CONTENT, 40, CONFIG.economy, rng=random.Random(11))
    job.timer = job.time_limit
    a_tiempo, _ = compute_payout(job, CONFIG.economy, 1.0)
    job.timer = -5.0
    tarde, _ = compute_payout(job, CONFIG.economy, 1.0)
    assert tarde < a_tiempo


def test_camion_roto_paga_menos():
    job = create_job(CONTENT, 40, CONFIG.economy, rng=random.Random(13))
    job.timer = job.time_limit * 0.5
    bueno, _ = compute_payout(job, CONFIG.economy, condition_fraction=1.0)
    roto, _ = compute_payout(job, CONFIG.economy, condition_fraction=0.05)
    assert roto < bueno


# ---------------------------------------------------------------------------
# Estado
# ---------------------------------------------------------------------------
def test_repostar_existe_y_cobra():
    """Regresión: repostar sencillamente no existía en el juego original."""
    s = new_state()
    s.fuel = 10.0
    dinero_antes = s.money
    assert s.refuel(price_per_liter=2.0) is True
    assert s.fuel == s.max_fuel
    assert s.money < dinero_antes


def test_repostaje_parcial_sin_dinero():
    """Sin esto, quedarte sin gasolina y sin dinero sería un bloqueo permanente."""
    s = new_state()
    s.fuel = 0.0
    s.add_money(-s.money + 20, "test")     # dejar exactamente 20
    assert s.money == 20
    assert s.refuel(price_per_liter=2.0) is True
    assert 0 < s.fuel < s.max_fuel
    assert s.money == 0


def test_no_se_compra_sin_dinero():
    s = new_state()
    s.add_money(-s.money, "test")
    assert s.money == 0
    assert s.buy_upgrade("engine") is False
    assert s.level_of("engine") == 1


def test_mejora_sube_de_precio_y_tiene_tope():
    s = new_state()
    s.add_money(10_000_000, "test")
    upg = CONTENT.upgrades["engine"]
    anterior = 0
    for _ in range(upg.max_level - 1):
        cost = s.upgrade_cost("engine")
        assert cost > anterior
        anterior = cost
        assert s.buy_upgrade("engine") is True
    assert s.is_maxed("engine")
    assert s.upgrade_cost("engine") is None
    assert s.buy_upgrade("engine") is False


def test_mejora_de_tanque_amplia_capacidad():
    s = new_state()
    s.add_money(100_000, "test")
    antes = s.max_fuel
    s.buy_upgrade("tank")
    assert s.max_fuel > antes


def test_el_dano_ahora_importa():
    """Regresión: el original quitaba 0.015/s, ~1h51m para romper el camión."""
    s = new_state()
    dps = CONFIG.damage.speeding_damage
    for _ in range(60):
        s.apply_damage(dps * 1.0, "speeding")   # 60 segundos a tope
    assert s.condition < s.max_condition * 0.6, (
        f"tras 60 s conduciendo pasado debería notarse, quedó {s.condition}")


def test_eventos_se_emiten():
    bus = EventBus()
    recibidos = []
    bus.on(Events.MONEY_CHANGED, lambda **kw: recibidos.append(kw))
    s = GameState(CONFIG, CONTENT, bus)
    s.add_money(100, "test")
    assert recibidos and recibidos[0]["amount"] == 100


def test_un_oyente_roto_no_tumba_el_bus():
    bus = EventBus()
    ok = []
    bus.on("x", lambda **kw: (_ for _ in ()).throw(RuntimeError("boom")))
    bus.on("x", lambda **kw: ok.append(1))
    bus.emit("x")            # no debe propagar la excepción
    assert ok == [1]


def test_guardar_y_cargar():
    """Regresión: no existía guardado, cerrabas y perdías todo."""
    s = new_state()
    s.add_money(5000, "test")
    s.buy_upgrade("engine")
    s.buy_upgrade("tank")
    s.fuel = 42.0
    s.condition = 71.0
    data = s.to_dict()

    s2 = new_state()
    s2.load_dict(data)
    assert s2.money == s.money
    assert s2.level_of("engine") == s.level_of("engine")
    assert s2.max_fuel == s.max_fuel
    assert abs(s2.fuel - 42.0) < 0.01
    assert abs(s2.condition - 71.0) < 0.01


def test_cargar_ignora_mejoras_desconocidas():
    s = new_state()
    s.load_dict({"upgrade_levels": {"no_existe": 9, "engine": 3}})
    assert "no_existe" not in s.upgrade_levels
    assert s.level_of("engine") == 3


# ---------------------------------------------------------------------------
# Runner sin pytest
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    fallos = 0
    pruebas = [(n, f) for n, f in sorted(globals().items())
               if n.startswith("test_") and callable(f)]
    for nombre, fn in pruebas:
        try:
            fn()
            print(f"  ok   {nombre}")
        except Exception as e:
            fallos += 1
            print(f"  FALLA {nombre}: {type(e).__name__}: {e}")
    print(f"\n{len(pruebas) - fallos}/{len(pruebas)} tests pasan")
    sys.exit(1 if fallos else 0)
