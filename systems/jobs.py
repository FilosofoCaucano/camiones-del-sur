"""
Sistema de trabajos
===================
El ciclo de un encargo: aceptar -> conducir a cargar -> conducir a entregar.

Este es el cambio más importante frente al original. Antes, cada trabajo
nuevo hacía `truck.teleport(...)` a la ciudad de salida: nunca conducías al
punto de recogida, aparecías allí. Se perdía la mitad del viaje, que es
justo la mitad que hace que un juego de camiones sea un juego de camiones.

Ahora:
  - Se acepta un encargo y hay que **ir conduciendo** a cargarlo.
  - El cronómetro arranca al cargar, no antes: llegar a recoger no es una
    carrera contra el reloj.
  - Entregar tarde paga menos y fallar cuesta dinero (antes era gratis:
    el trabajo se reemplazaba solo y sin consecuencia).
  - El siguiente encargo sale de la ciudad donde acabas de entregar, así el
    viaje encadena de forma natural.
"""
from __future__ import annotations

from core.context import GameContext
from core.events import Events
from core.idiomas import t
from core.mathutils import dist2d, money
from domain.jobs import NoJobAvailable, compute_payout, create_job_offers
from systems.base import System


class JobSystem(System):
    name = "jobs"

    def __init__(self):
        self.offers: list = []
        self._last_city: str | None = None

    # ------------------------------------------------------------------
    def start(self, ctx: GameContext) -> None:
        if ctx.state.current_job is None and not self.offers:
            self.generate_offers(ctx)

    # ------------------------------------------------------------------
    # Ofertas
    # ------------------------------------------------------------------
    def generate_offers(self, ctx: GameContext, from_city: str | None = None) -> None:
        """Prepara la lista de encargos disponibles en la ciudad actual."""
        if from_city is None:
            city, dist = ctx.nearest_city()
            from_city = city.id if city else None
        self._last_city = from_city

        try:
            self.offers = create_job_offers(
                ctx.content, ctx.state.capacity, ctx.config.economy,
                count=3, rng=ctx.rng, from_city=from_city)
        except NoJobAvailable as e:
            self.offers = []
            ctx.bus.emit(Events.NOTIFY, text=str(e), kind="bad")

    def accept(self, ctx: GameContext, index: int) -> bool:
        if ctx.state.current_job is not None:
            ctx.bus.emit(Events.NOTIFY, text=t("Ya tienes un encargo en curso"), kind="warn")
            return False
        if not (0 <= index < len(self.offers)):
            return False

        job = self.offers[index]
        ctx.state.current_job = job
        self.offers = []
        ctx.bus.emit(Events.JOB_ACCEPTED, job=job)

        start = ctx.content.city(job.start_city)
        end = ctx.content.city(job.end_city)
        ctx.bus.emit(Events.NOTIFY,
                     text=t("Encargo aceptado. Recoge en {ciudad}", ciudad=start.name), kind="good")
        return True

    def abandon(self, ctx: GameContext) -> None:
        """Renunciar cuesta dinero: así rendirse no es siempre la mejor jugada."""
        job = ctx.state.current_job
        if job is None:
            return
        fine = ctx.config.economy.failed_job_fine
        ctx.state.current_job = None
        ctx.state.stats["failed"] += 1
        ctx.state.add_money(-fine, reason="abandon_job")
        ctx.bus.emit(Events.JOB_FAILED, job=job, fine=fine, reason="abandoned")
        ctx.bus.emit(Events.NOTIFY, text=t("Encargo abandonado: {precio}", precio=money(-fine)),
                     kind="bad")
        self.generate_offers(ctx)

    # ------------------------------------------------------------------
    # Bucle
    # ------------------------------------------------------------------
    def update(self, dt: float, ctx: GameContext) -> None:
        job = ctx.state.current_job
        truck = ctx.truck

        if job is None or job.delivered:
            return

        world = ctx.config.world

        # --- Fase 1: ir a cargar (sin reloj) ---
        if not job.picked_up:
            d = dist2d(truck.x, truck.z, job.start_pos[0], job.start_pos[2])
            if d < world.delivery_radius and abs(truck.speed) < 6.0:
                job.picked_up = True
                dest = ctx.content.city(job.end_city)
                ctx.bus.emit(Events.CARGO_LOADED, job=job)
                ctx.bus.emit(
                    Events.NOTIFY,
                    text=t("Carga lista: {carga}. Rumbo a {ciudad}", carga=t(job.cargo_name),
                           ciudad=dest.name),
                    kind="good")
            return

        # --- Fase 2: llevarlo (con reloj) ---
        job.timer -= dt

        d = dist2d(truck.x, truck.z, job.end_pos[0], job.end_pos[2])
        if d < world.delivery_radius and abs(truck.speed) < 6.0:
            self._deliver(ctx, job)
            return

        # El reloj a cero no cancela el encargo: sigues pudiendo entregar,
        # solo que cobrando la mitad. Se avisa una vez.
        if job.expired and not getattr(job, "_warned_late", False):
            job._warned_late = True
            ctx.bus.emit(Events.NOTIFY,
                         text=t("Se acabó el tiempo: la entrega paga la mitad"), kind="bad")

    # ------------------------------------------------------------------
    def _deliver(self, ctx: GameContext, job) -> None:
        payout, breakdown = compute_payout(
            job, ctx.config.economy, ctx.state.condition_fraction)

        job.delivered = True
        ctx.state.current_job = None
        ctx.state.stats["delivered"] += 1
        ctx.state.add_money(payout, reason="delivery")

        ctx.bus.emit(Events.JOB_DELIVERED, job=job, payout=payout, breakdown=breakdown)

        city = ctx.content.city(job.end_city)
        ctx.bus.emit(Events.NOTIFY,
                     text=t("Entregado en {ciudad}: +{precio}", ciudad=city.name,
                            precio=money(payout)), kind="good")

        # El siguiente encargo sale de aquí: el viaje encadena solo.
        self.generate_offers(ctx, from_city=job.end_city)
