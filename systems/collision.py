"""
Sistema de colisiones
=====================
Corre justo después de conducir: la física mueve el camión y esto lo saca de
donde no debería estar.

Antes del refactor no existía ni un `collider` en todo el proyecto: se
atravesaban edificios, árboles y gasolineras, y lo único que te paraba era
el borde del mundo.
"""
from __future__ import annotations

from core.context import GameContext
from core.events import Events
from core.idiomas import t
from systems.base import System

# Cuánto castiga cada tipo de obstáculo. Llevarse un árbol por delante no
# puede costar lo mismo que empotrarse contra un edificio.
DAMAGE_FACTOR = {
    "building": 1.0,
    "shop": 0.9,
    "pump": 0.8,
    "pillar": 0.6,
    "tree": 0.35,
}

NOMBRES = {
    "building": "un edificio",
    "shop": "una tienda",
    "pump": "un surtidor",
    "pillar": "un pilar",
    "tree": "un árbol",
}


class CollisionSystem(System):
    name = "collision"

    def __init__(self):
        self._cooldown = 0.0
        self._was_touching = False

    def update(self, dt: float, ctx: GameContext) -> None:
        if self._cooldown > 0.0:
            self._cooldown -= dt

        world = getattr(ctx, "collision", None)
        if world is None:
            return

        from domain.collision import truck_samples
        impact = world.resolve(ctx.truck, truck_samples(ctx.mods.load_ratio))

        if not impact.hit:
            self._was_touching = False
            return

        # Rozar un muro mientras avanzas no debe soltar un aviso por frame.
        # Solo cuenta como "choque" el impacto con fuerza y con margen desde
        # el anterior.
        golpe_real = (impact.severity > 0.10
                      and self._cooldown <= 0.0
                      and not self._was_touching)
        self._was_touching = True

        if not golpe_real:
            return

        self._cooldown = 0.7
        cfg = ctx.config.damage
        factor = DAMAGE_FACTOR.get(impact.kind, 1.0)
        dano = cfg.collision_damage * impact.severity * factor

        # La carga frágil sufre más en un golpe.
        job = ctx.state.current_job
        if job is not None and job.picked_up:
            dano *= 1.0 + 0.4 * (job.fragile - 1.0)

        ctx.state.apply_damage(dano, f"collision:{impact.kind}")
        ctx.state.stats["collisions"] += 1
        ctx.bus.emit(Events.COLLISION, severity=impact.severity, kind=impact.kind)

        if impact.severity > 0.45:
            ctx.bus.emit(Events.NOTIFY,
                         text=t("¡Choque contra {cosa}!",
                                cosa=t(NOMBRES.get(impact.kind, "un obstáculo"))),
                         kind="bad")
