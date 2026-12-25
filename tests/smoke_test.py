"""
Smoke test de integración
=========================
Arranca el juego de verdad (ventana incluida), entra en la escena de
conducción y simula frames pisando el acelerador, para comprobar que el
mundo se construye, los sistemas corren y la interfaz se refresca sin
reventar.

Los tests de tests/test_domain.py cubren las reglas sin ursina. Éste cubre
justo lo que aquéllos no pueden: el pegamento con el motor gráfico.

    python tests/smoke_test.py
"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

FRAMES = 420          # ~7 segundos a 60 fps
DT = 1 / 60


def main() -> int:
    from ursina import application, held_keys

    from core import idiomas
    from core.app import Game
    from core.events import Events

    errores: list[str] = []

    game = Game()
    game.config.window.width = 800
    game.config.window.height = 600
    game._setup_window()
    game._register_scenes()

    # Registrar cualquier aviso que emita el juego, para verlos en el informe.
    avisos: list[str] = []
    game.bus.on(Events.NOTIFY, lambda text, kind="info", **_:
                avisos.append(f"[{kind}] {text}"))

    game.scenes.go_to("drive", load_save=False)
    game.scenes.update(0.0)          # aplica el cambio de escena

    scene = game.scenes.current
    ctx = game.ctx
    assert ctx is not None, "la escena de conducción no creó contexto"

    print(f"mundo: {getattr(scene.world, 'tree_count', '?')} árboles, "
          f"{len(ctx.content.routes)} carreteras, "
          f"{len(ctx.content.cities)} ciudades")
    print(f"repostaje disponible en {len(ctx.content.refuel_points())} puntos")

    # Aceptar el primer encargo disponible.
    if scene.job_system.offers:
        scene.job_system.accept(ctx, 0)
        job = ctx.state.current_job
        print(f"encargo: {job.cargo_name} {job.start_city} -> {job.end_city} "
              f"({job.distance:.0f} m, ${job.reward:,})")
    else:
        errores.append("no se generó ninguna oferta de encargo")

    # Conducir hacia el punto de recogida.
    held_keys["w"] = 1

    pos_inicial = (ctx.truck.x, ctx.truck.z)
    fuel_inicial = ctx.state.fuel

    from core.mathutils import dist2d
    recogido = False
    entregado = False

    # Detector de atasco: ahora que hay colisiones, ir en línea recta al
    # destino puede meter el camión contra un edificio. Si lleva un rato sin
    # avanzar, gira para rodearlo.
    desvio = 0
    ultima_pos = (ctx.truck.x, ctx.truck.z)
    quieto = 0
    choques = 0

    for frame in range(FRAMES):
        job = ctx.state.current_job
        if job is not None:
            objetivo = job.start_pos if not job.picked_up else job.end_pos
            d = dist2d(ctx.truck.x, ctx.truck.z, objetivo[0], objetivo[2])

            # ¿Avanza?
            movido = dist2d(ctx.truck.x, ctx.truck.z, *ultima_pos)
            ultima_pos = (ctx.truck.x, ctx.truck.z)
            if movido < 0.05:
                quieto += 1
            else:
                quieto = 0

            if quieto > 20 and desvio == 0:
                desvio = 90          # frames girando para esquivar
                choques += 1

            if desvio > 0:
                desvio -= 1
                held_keys["w"] = 0
                held_keys["s"] = 1 if desvio > 45 else 0   # atrás y luego gira
                held_keys["a"] = 1
            else:
                held_keys["a"] = 0
                ctx.truck.face_towards(objetivo[0], objetivo[2])
                if d < 25:
                    held_keys["w"] = 0
                    held_keys["s"] = 1     # frenar para poder cargar
                else:
                    held_keys["w"] = 1
                    held_keys["s"] = 0

            if job.picked_up and not recogido:
                recogido = True
                print(f"  frame {frame}: carga recogida")
        elif recogido and not entregado:
            entregado = True
            print(f"  frame {frame}: carga entregada")

        try:
            game.scenes.update(DT)
            application.base.taskMgr.step()
        except Exception:
            errores.append(f"excepción en el frame {frame}:\n{traceback.format_exc()}")
            break

        # Probar los paneles a mitad de camino.
        if frame == 200:
            for tecla in ("j", "j", "c", "escape", "escape"):
                try:
                    game.scenes.input(tecla)
                    game.scenes.update(DT)
                except Exception:
                    errores.append(f"excepción con la tecla '{tecla}':\n"
                                   f"{traceback.format_exc()}")

    held_keys["w"] = 0
    held_keys["s"] = 0
    held_keys["a"] = 0

    if not recogido:
        errores.append("el camión nunca llegó a cargar la mercancía")
    print(f"obstáculos en el mundo: {ctx.collision.count}   "
          f"maniobras de esquiva: {choques}")

    # ---- Comprobaciones ----
    truck = ctx.truck
    recorrido = ((truck.x - pos_inicial[0]) ** 2 +
                 (truck.z - pos_inicial[1]) ** 2) ** 0.5

    print(f"\nrecorrido en linea recta: {recorrido:.0f} m   "
          f"distancia total: {truck.distance_travelled:.0f} m   "
          f"velocidad final: {truck.speed_kmh:.0f} km/h")
    print(f"gasolina: {fuel_inicial:.1f} -> {ctx.state.fuel:.1f} L")
    print(f"estado del camión: {ctx.state.condition:.1f} / {ctx.state.max_condition}")
    print(f"dinero: ${ctx.state.money:,}")
    print(f"en asfalto: {ctx.mods.on_road}   carga: {ctx.mods.load_ratio:.2f}")

    if recorrido < 50:
        errores.append(f"el camión apenas se movió ({recorrido:.1f} m)")
    if ctx.state.fuel >= fuel_inicial:
        errores.append("conducir no consumió gasolina")
    if abs(truck.x) > ctx.config.world.bounds + 1 or abs(truck.z) > ctx.config.world.bounds + 1:
        errores.append("el camión se salió de los límites del mundo")

    # Probar los servicios: teletransportar a una ciudad y repostar/reparar.
    ciudad = ctx.content.city_list()[0]
    truck.place_at(ciudad.x, ciudad.z, 0.0)
    ctx.state.fuel = 10.0
    ctx.state.condition = 50.0
    game.scenes.update(DT)

    sp = scene.service_system.current
    if sp is None:
        errores.append("parado en una ciudad no se detectó ningún servicio")
    else:
        print(f"\nservicios en {sp.name}: repostar={sp.can_refuel} "
              f"reparar={sp.can_repair} taller={sp.can_shop}")
        dinero_antes = ctx.state.money
        game.scenes.input("f")
        if ctx.state.fuel <= 10.0:
            errores.append("repostar no llenó el tanque")
        game.scenes.input("r")
        if ctx.state.condition <= 50.0:
            errores.append("reparar no arregló el camión")
        if ctx.state.money >= dinero_antes:
            errores.append("los servicios no cobraron nada")

    # Guardar y cargar.
    if not game.saves.save(ctx):
        errores.append("no se pudo guardar la partida")
    else:
        print(f"guardado en {game.saves.path.name}")

    if avisos:
        print("\navisos emitidos:")
        for a in avisos[:12]:
            print("  ", a)

    if idiomas.faltan:
        errores.append(f"textos sin traducir: {sorted(idiomas.faltan)}")

    # ---- Informe ----
    print()
    if errores:
        print(f"FALLOS ({len(errores)}):")
        for e in errores:
            print("  -", e)
        return 1

    print("SMOKE TEST OK: el juego arranca, construye el mundo, conduce, "
          "consume gasolina, cobra servicios y guarda.")
    return 0


if __name__ == "__main__":
    codigo = 1
    try:
        codigo = main()
    except Exception:
        traceback.print_exc()
        codigo = 1
    finally:
        import os
        sys.stdout.flush()
        os._exit(codigo)
