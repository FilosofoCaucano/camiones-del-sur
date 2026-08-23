"""
Captura de pantalla
===================
Arranca el juego, coloca el camión en un sitio con contexto y guarda una
imagen. Sirve para comprobar de un vistazo cosas que ningún test unitario
detecta: que los colores salen bien, que las carreteras tienen sus líneas y
que el HUD se lee.

    python tests/screenshot.py [ruta_salida.png]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DEST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("captura.png")


def main() -> int:
    from ursina import application, held_keys

    from core.app import Game
    from core.mathutils import dist2d

    game = Game()
    game.config.window.width = 1280
    game.config.window.height = 720
    game._setup_window()
    game._register_scenes()
    game.scenes.go_to("drive", load_save=False)
    game.scenes.update(0.0)

    scene = game.scenes.current
    ctx = game.ctx

    # Aceptar encargo y colocar el camión en la carretera entre dos ciudades,
    # mirando hacia la ciudad de destino: así en la imagen salen asfalto,
    # arcenes, línea central, vegetación y una ciudad al fondo.
    if scene.job_system.offers:
        scene.job_system.accept(ctx, 0)

    a = ctx.content.city("bogota")
    b = ctx.content.city("medellin")
    t = 0.72                                    # cerca del destino
    x = a.x + (b.x - a.x) * t
    z = a.z + (b.z - a.z) * t
    ctx.truck.place_at(x, z, 0.0)
    ctx.truck.face_towards(b.x, b.z)
    ctx.truck.speed = 22.0

    job = ctx.state.current_job
    if job is not None:
        job.picked_up = True                    # remolque cargado
    ctx.state.fuel = ctx.state.max_fuel * 0.62
    ctx.state.condition = ctx.state.max_condition * 0.78

    # Unos cuantos frames para que la cámara se asiente y el HUD se rellene.
    for _ in range(30):
        ctx.truck.speed = 22.0
        game.scenes.update(1 / 60)
        application.base.taskMgr.step()

    # Panda3D quiere su propio tipo Filename, no una ruta de Windows, y el
    # buffer solo está listo justo después de renderizar un frame.
    from panda3d.core import Filename
    base = application.base
    base.graphicsEngine.renderFrame()
    base.graphicsEngine.renderFrame()

    destino = Filename.fromOsSpecific(str(DEST.resolve()))
    ok = base.win.saveScreenshot(destino)
    if not ok:
        print("ERROR: saveScreenshot devolvió False")
        return 1

    print(f"captura guardada en: {DEST.resolve()}")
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
