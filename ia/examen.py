"""
El examen de manejo
===================
Pone al piloto a hacer encargos completos en los mapas del juego, con las
mismas reglas: física, choques, daño, gasolina y reloj. La escuela
(`ia/entrenar.py`) nunca le mostró estos mapas.

    python ia/examen.py            los dos mapas, y el chofer de reglas para comparar
    python ia/examen.py 200        con más encargos por mapa
"""
from __future__ import annotations

import random
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import GameConfig  # noqa: E402
from content.loader import MAPAS, load_content  # noqa: E402
from core.context import create_context  # noqa: E402
from core.events import EventBus, Events  # noqa: E402
from core.mathutils import clamp, dist2d  # noqa: E402
from domain.collision import truck_samples  # noqa: E402
from domain.jobs import create_job  # noqa: E402
from domain.piloto import Piloto  # noqa: E402
from systems.collision import CollisionSystem  # noqa: E402
from systems.damage import DamageSystem  # noqa: E402
from systems.fuel import FuelSystem  # noqa: E402
from systems.jobs import JobSystem  # noqa: E402

DT = 1 / 60


class ReglasFijas:
    """El profesor de la escuela, para saber si el alumno lo superó."""
    neuronas = [0.0] * 16

    def __call__(self, ve):
        volante = clamp(2.6 * ve[2] + 0.8 * ve[0], -1, 1) if ve[3] >= 0 else (1.0 if ve[2] >= 0 else -1.0)
        curva = max(abs(ve[4]), abs(ve[2]))
        quiere = 0.84 * clamp(1.15 - curva, 0.35, 1) * clamp(ve[10] * 1.1 - 0.1, 0.05, 1)
        return volante, clamp(6 * (quiere - ve[11]), -1, 1)


def viaje(mapa: str, semilla: int, red=None) -> dict:
    """Un encargo entero: ir por la carga, cargar y entregar."""
    rng = random.Random(semilla)
    ctx = create_context(GameConfig(), load_content(mapa), EventBus())
    ctx.state.upgrade_levels["engine"] = rng.randint(1, 3) if "engine" in ctx.state.upgrade_levels else 1
    trabajos = JobSystem()
    sistemas = [CollisionSystem(), FuelSystem(), DamageSystem(), trabajos]
    for s in sistemas:
        s.start(ctx)

    # Sale de una plaza cualquiera, por la mitad, mirando hacia una de sus carreteras.
    ciudad = rng.choice(ctx.content.city_list())
    ctx.truck.place_at(ciudad.x, ciudad.z)
    via = rng.choice([s for s in ctx.roads.segments if ciudad.id in (s.a_id, s.b_id)])
    otra = ctx.content.city(via.b_id if via.a_id == ciudad.id else via.a_id)
    ctx.truck.face_towards(otra.x, otra.z)

    job = ctx.state.current_job = create_job(ctx.content, ctx.state.capacity, ctx.config.economy, rng)
    pagos = []
    ctx.bus.on(Events.JOB_DELIVERED, lambda payout, **_: pagos.append(payout))
    piloto = Piloto(ctx.content, ctx.roads, red)
    t = fuera = 0.0
    limite = 90 + (dist2d(ciudad.x, ciudad.z, job.start_pos[0], job.start_pos[2]) + job.distance) / 5
    while not pagos and t < limite and ctx.state.fuel > 0:
        destino = job.end_city if job.picked_up else job.start_city
        if destino != piloto.destino:
            piloto.ir_a(destino, ctx.truck.x, ctx.truck.z)
        m = ctx.mods
        m.load_ratio = clamp(job.weight / ctx.state.capacity, 0, 1) if job.picked_up else 0.0
        m.on_road = ctx.roads.is_on_road(ctx.truck.x, ctx.truck.z)
        m.broken, m.engine_bonus, m.brake_bonus = ctx.state.is_broken, ctx.state.engine_bonus, ctx.state.brake_bonus
        piloto.manejar(DT, ctx.truck, m, ctx.controls)
        ctx.truck.step(DT, ctx.controls, m)
        for s in sistemas:
            s.update(DT, ctx)
        t += DT
        fuera += DT * (not m.on_road)
    return dict(entrega=bool(pagos), a_tiempo=bool(pagos) and not job.expired, choques=ctx.state.stats["collisions"],
                estado=100 * ctx.state.condition_fraction, fuera=100 * fuera / t, segundos=t,
                sitio=(ciudad.id, job.start_city, job.end_city, round(ctx.truck.x), round(ctx.truck.z)))


def _uno(a):
    mapa, semilla, reglas = a
    return viaje(mapa, semilla, ReglasFijas() if reglas else None)


def examen(pool, mapa: str, n: int, reglas=False) -> list[dict]:
    return pool.map(_uno, [(mapa, 1000 + i, reglas) for i in range(n)])


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    print(f"{n} encargos por mapa\n{'':32}entrega  a tiempo  choques  estado  fuera de la vía  segundos")
    with Pool() as pool:
        for mapa in MAPAS:
            for nombre, reglas in (("la red", False), ("chofer de reglas", True)):
                R = examen(pool, mapa, n, reglas)
                m = lambda k: sum(r[k] for r in R) / n
                print(f"{mapa + ', ' + nombre:32}{100 * m('entrega'):5.0f} %{100 * m('a_tiempo'):8.0f} %{m('choques'):9.2f}"
                      f"{m('estado'):6.0f} %{m('fuera'):15.1f} %{m('segundos'):10.0f}", flush=True)
                if "-v" in sys.argv:
                    print("   sin entregar:", [r["sitio"] for r in R if not r["entrega"]][:8])


if __name__ == "__main__":
    main()
