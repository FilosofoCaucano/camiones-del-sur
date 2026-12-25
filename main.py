"""
Camiones Del Sur 3D
===================
Simulador de transporte por carretera.

    python main.py

Controles
---------
  W / flecha arriba     acelerar
  S / flecha abajo      frenar y marcha atrás
  A / D                 girar
  SHIFT                 freno de mano
  C                     cambiar de cámara (persecución / lejana / cabina)
  F                     repostar (parado en una gasolinera)
  R                     reparar (parado en un taller)
  T                     abrir el taller de mejoras
  J                     ver los encargos disponibles
  K                     abandonar el encargo actual (con multa)
  F5                    guardar
  P                     tomar una foto
  ESC                   pausa

Este archivo solo arranca el juego. Toda la lógica vive en:

  core/      bus de eventos, escenas, contexto, guardado, aplicación
  domain/    reglas puras, sin ursina — es lo que cubren los tests
  systems/   una mecánica por archivo (conducción, gasolina, daño, encargos)
  world/     lo que se ve en 3D
  ui/        HUD y paneles
  content/   ciudades, cargas y mejoras en JSON, editables sin programar

Para añadir contenido no hace falta tocar código: edita los archivos de
content/data/. Para añadir una mecánica, crea un sistema en systems/ y
regístralo en scenes/drive_scene.py.
"""
from __future__ import annotations

import sys


def main() -> int:
    try:
        from content.loader import ContentError
    except ImportError:
        print("No se encuentran los módulos del juego. "
              "Ejecuta main.py desde la carpeta del proyecto.")
        return 1

    try:
        from core import idiomas
        from core.app import Game
        from core.save import SAVE_PATH
    except ImportError as e:
        print(f"Falta una dependencia: {e}")
        print("Instálalas con:  pip install -r requirements.txt")
        return 1

    idiomas.recordar_en(SAVE_PATH.parent)
    try:
        game = Game()
        if "--comprobar" in sys.argv:
            return game.self_check()
    except ContentError as e:
        # Un JSON mal escrito se explica en claro, no como un KeyError pelado.
        print("=" * 70)
        print("ERROR EN LOS ARCHIVOS DE CONTENIDO")
        print("=" * 70)
        print(e)
        print("=" * 70)
        return 1

    game.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
