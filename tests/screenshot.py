"""
Fotos del juego
===============
Arranca el juego, coloca el camión en un sitio con contexto y guarda una
imagen. Sirve para comprobar de un vistazo lo que ningún test unitario
detecta: que los colores salen bien, que las carreteras tienen sus líneas y
que el tablero se lee.

    python tests/screenshot.py [salida.png] [conduciendo | menu | encargos | taller | pausa | piloto] [es | en | pt] [colombia | valle]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DEST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("captura.png")
SHOT = sys.argv[2] if len(sys.argv) > 2 else "conduciendo"
LANG = sys.argv[3] if len(sys.argv) > 3 else "es"
MAPA = sys.argv[4] if len(sys.argv) > 4 else "colombia"
SIZE = (1280, 720)


def main() -> int:
    from ursina import application

    from core import idiomas
    from core.app import Game

    idiomas.poner(LANG)

    game = Game()
    # Una partida aparte: la foto no debe tocar la tuya.
    game.saves.path = DEST.resolve().with_suffix(".savegame.json")
    game.config.window.width, game.config.window.height = SIZE
    game.use_map(MAPA)
    game._setup_window()
    game._register_scenes()
    base = application.base

    def frames(n: int, speed: float | None = None) -> None:
        for _ in range(n):
            if speed is not None:
                game.ctx.truck.speed = speed
            game.scenes.update(1 / 60)
            base.taskMgr.step()

    if SHOT == "menu":
        game.scenes.go_to("menu")
        frames(30)
    else:
        game.scenes.go_to("drive", load_save=False)
        frames(1)
        scene, ctx = game.scenes.current, game.ctx
        ctx.rng.seed(4)
        scene.job_system.generate_offers(ctx)

        if SHOT == "encargos":
            scene.on_input("j")
            frames(5)
        elif SHOT == "pausa":
            scene.on_input("escape")
            frames(5)
        elif SHOT == "piloto":
            # Maneja la red: sale de la primera ciudad, cargada, y se la mira en plena vía.
            scene.job_system.accept(ctx, 0)
            ctx.state.current_job.picked_up = True
            scene.on_input("i")
            frames(900)
        elif SHOT == "taller":
            ctx.state.add_money(950, reason="foto")
            ctx.state.condition = 78.0
            ctx.state.fuel = 62.0
            frames(2)
            scene.on_input("t")
            frames(5)
        else:
            # En la carretera, cargado y llegando a una ciudad, con el sol de espaldas.
            while not any(o.end_city == "bogota" for o in scene.job_system.offers):
                scene.job_system.generate_offers(ctx, from_city="medellin")
            scene.job_system.accept(ctx, next(
                i for i, o in enumerate(scene.job_system.offers) if o.end_city == "bogota"))
            job = ctx.state.current_job
            job.picked_up = True
            job.timer *= 0.7
            a, b = ctx.content.city(job.start_city), ctx.content.city(job.end_city)
            t = 0.30
            ctx.truck.place_at(a.x + (b.x - a.x) * t, a.z + (b.z - a.z) * t, 0.0)
            ctx.truck.face_towards(b.x, b.z)
            ctx.state.fuel = ctx.state.max_fuel * 0.62
            ctx.state.condition = ctx.state.max_condition * 0.78
            scene.camera_rig._snap()
            frames(270, speed=22.0)

    # Panda3D quiere su propio tipo Filename, no una ruta de Windows, y el
    # búfer solo está listo justo después de renderizar un cuadro.
    from panda3d.core import Filename
    base.graphicsEngine.renderFrame()
    base.graphicsEngine.renderFrame()
    ok = base.win.saveScreenshot(Filename.fromOsSpecific(str(DEST.resolve())))
    game.saves.delete()
    if not ok:
        print("ERROR: no se pudo guardar la foto")
        return 1
    print(f"foto guardada en: {DEST.resolve()}")
    return 0


if __name__ == "__main__":
    import os
    import traceback
    codigo = 1
    try:
        codigo = main()
    except Exception:
        traceback.print_exc()
    finally:
        sys.stdout.flush()
        os._exit(codigo)
