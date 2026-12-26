"""
Guardado de partida
===================
El juego original no guardaba nada: cerrabas y perdías todo el progreso.

Se escribe primero a un archivo temporal y luego se renombra, para que un
cierre a destiempo no deje el guardado a medias y corrupto.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

SAVE_VERSION = 1


def _default_path() -> Path:
    """
    Junto al código si se juega desde el repositorio. El ejecutable se
    descomprime en una carpeta temporal, así que guarda en la del usuario.
    """
    if getattr(sys, "frozen", False):
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home())
        return base / "CamionesDelSur" / "savegame.json"
    return Path(__file__).resolve().parent.parent / "savegame.json"


def photos_folder() -> Path:
    """Las fotos de la tecla P: en Imágenes, o en `fotos/` si se juega desde el código."""
    if getattr(sys, "frozen", False):
        return Path.home() / "Pictures" / "Camiones del Sur"
    return Path(__file__).resolve().parent.parent / "fotos"


SAVE_PATH = _default_path()


class SaveManager:
    def __init__(self, path: Path = SAVE_PATH):
        self.path = path

    def exists(self) -> bool:
        return self.path.exists()

    def map(self) -> str:
        """El mapa de la partida guardada. Las de antes no lo decían: eran de Colombia."""
        try:
            return str(json.loads(self.path.read_text(encoding="utf-8")).get("map", "colombia"))
        except (OSError, ValueError, AttributeError):
            return "colombia"

    # ------------------------------------------------------------------
    def save(self, ctx) -> bool:
        data = {
            "version": SAVE_VERSION,
            "map": ctx.content.mapa,
            "state": ctx.state.to_dict(),
            "truck": {
                "x": ctx.truck.x,
                "z": ctx.truck.z,
                "heading": ctx.truck.heading,
                "distance": ctx.truck.distance_travelled,
            },
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False),
                           encoding="utf-8")
            tmp.replace(self.path)
            return True
        except OSError as e:
            print(f"[save] No se pudo guardar: {e}")
            return False

    # ------------------------------------------------------------------
    def load(self, ctx) -> bool:
        if not self.exists():
            return False
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"[save] Guardado ilegible, se empieza de cero: {e}")
            return False

        if data.get("version") != SAVE_VERSION:
            print("[save] El guardado es de otra versión; se empieza de cero.")
            return False

        ctx.state.load_dict(data.get("state", {}))

        t = data.get("truck", {})
        ctx.truck.place_at(float(t.get("x", 0.0)), float(t.get("z", 0.0)),
                           float(t.get("heading", 0.0)))
        ctx.truck.distance_travelled = float(t.get("distance", 0.0))
        return True

    def delete(self) -> None:
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            pass
