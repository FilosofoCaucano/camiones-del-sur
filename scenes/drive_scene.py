"""
Escena de conducción
====================
Monta el mundo, los sistemas y la interfaz, y los conecta.

Compárese con el `GameManager.update` original, que en un solo bloque
mezclaba: temporizador del encargo, detección de entrega, pago, reparación
por tecla y cambio de trabajo. Aquí esta escena **no contiene reglas de
juego**: solo crea las piezas, reparte el frame y traduce teclas a acciones.
Las reglas viven cada una en su sistema.
"""
from __future__ import annotations

from ursina import Entity, application, camera, color, destroy

from core.context import create_context
from core.events import Events
from core.idiomas import t
from core.scene import Scene
from systems.base import SystemRunner
from systems.collision import CollisionSystem
from systems.damage import DamageSystem
from systems.driving import DrivingSystem
from systems.fuel import FuelSystem
from systems.jobs import JobSystem
from systems.services import ServiceSystem
from ui.hud import HUD
from ui.jobboard import JobBoardPanel
from ui.pause import PausePanel
from ui.shop import ShopPanel
from world.camera_rig import CameraRig
from world.truck_view import TruckView


class DriveScene(Scene):
    name = "drive"

    def on_enter(self, load_save: bool = False, **kwargs) -> None:
        app = self.app

        # --- Partida ---
        self.ctx = create_context(app.config, app.content, app.bus)
        app.ctx = self.ctx

        # --- Mundo ---
        # Lo guarda la aplicación. Sale del mismo trazado que las colisiones.
        self.world = app.get_world()
        self.truck_view = TruckView(self.ctx.truck)
        self.camera_rig = CameraRig(self.ctx.truck, app.config.camera)

        # --- Sistemas: el orden importa (input -> física -> consecuencias) ---
        self.job_system = JobSystem()
        self.service_system = ServiceSystem()
        self.driving = DrivingSystem()
        self.systems = SystemRunner(self.ctx, [
            self.driving,
            # Justo después de conducir: la física mueve, esto corrige.
            CollisionSystem(),
            FuelSystem(),
            DamageSystem(),
            self.job_system,
            self.service_system,
        ])

        # --- Posición inicial ---
        if load_save and app.saves.load(self.ctx):
            self.ctx.bus.emit(Events.NOTIFY, text=t("Partida cargada"), kind="good")
        else:
            self._spawn_at_city(app.content.city_list()[0])

        # Tanto al empezar como al cargar: si el camión quedaría dentro de un
        # obstáculo, se busca hueco. Sin esto se queda empotrado sin salida.
        self._ensure_clear_spawn()

        self.systems.start()

        # --- Interfaz ---
        self.hud = HUD(self.ctx)
        self.shop = ShopPanel(self.ctx)
        self.jobboard = JobBoardPanel(self.ctx, self.job_system)
        self.pause = PausePanel(
            self.ctx,
            on_resume=self._resume,
            on_save=self._save_game,
            on_menu=lambda: self.app.scenes.go_to("menu"),
            on_quit=self.app.quit,
        )
        self.panels = [self.shop, self.jobboard, self.pause]

        self._game_over_sub = self.ctx.bus.on(Events.FUEL_EMPTY, self._check_stuck)
        self.ctx.bus.emit(Events.GAME_STARTED)

        self._job_shown = ()
        self._point_to_job()
        self.truck_view.sync()
        self.camera_rig.update(0.0)

    # ------------------------------------------------------------------
    def on_update(self, dt: float) -> None:
        # dt disparatado (arrastrar la ventana, un pico de carga) rompería la
        # física con un salto enorme. Se acota.
        dt = min(dt, 0.05)

        # En pausa el mundo sigue montado pero el tiempo no corre.
        if self.pause.is_open:
            self.pause.refresh()
            return

        self.systems.update(dt)
        self.truck_view.sync(dt)
        self.camera_rig.update(dt)

        self.shop.service_point = self.service_system.current
        self.hud.update(dt, self.service_system.current)
        self._point_to_job()

        for panel in self.panels:
            if panel.is_open:
                panel.refresh()

    def _point_to_job(self) -> None:
        """Columna de luz en la plaza a la que hay que ir, y franja de la carga."""
        job = self.ctx.state.current_job
        clave = None if job is None else (id(job), job.picked_up)
        if clave == self._job_shown:
            return
        self._job_shown = clave
        if job is None:
            self.world.set_target(None)
            self.truck_view.set_cargo(None)
            return
        self.world.set_target(job.end_pos if job.picked_up else job.start_pos,
                              loading=not job.picked_up)
        carga = next((c for c in self.ctx.content.cargo_list() if c.id == job.cargo_id), None)
        self.truck_view.set_cargo(carga.color if job.picked_up and carga else None)

    # ------------------------------------------------------------------
    def on_input(self, key: str) -> None:
        ctx = self.ctx

        if key == "escape":
            abierto = next((p for p in self.panels if p.is_open), None)
            if abierto:
                abierto.close()
            else:
                self.pause.open()
            return

        # Teclas que solo tienen sentido con los paneles cerrados
        if any(p.is_open for p in self.panels):
            if key == "t" and self.shop.is_open:
                self.shop.close()
            elif key == "j" and self.jobboard.is_open:
                self.jobboard.close()
            return

        if key == "c":
            modo = self.camera_rig.cycle()
            nombres = {"chase": "Persecución", "far": "Lejana", "cockpit": "Cabina"}
            ctx.bus.emit(Events.NOTIFY, text=t("Cámara: {nombre}", nombre=t(nombres.get(modo, modo))),
                         kind="info")

        elif key == "f":
            self.service_system.try_refuel(ctx)

        elif key == "r":
            self.service_system.try_repair(ctx)

        elif key == "t":
            if self.service_system.can_shop():
                self.shop.open()
            else:
                ctx.bus.emit(Events.NOTIFY,
                             text=t("El taller está en las ciudades grandes"), kind="warn")

        elif key == "j":
            self.jobboard.open()

        elif key == "i":
            self.driving.cambiar_piloto(ctx)

        elif key == "k":
            self.job_system.abandon(ctx)

        elif key == "f5":
            self._save_game()

    # ------------------------------------------------------------------
    def _spawn_at_city(self, city) -> None:
        """
        Deja el camión en la plaza de la ciudad, mirando hacia una de sus
        carreteras. La plaza está garantizada libre de edificios (lo cubre
        `test_las_zonas_de_entrega_estan_despejadas`).
        """
        truck = self.ctx.truck
        truck.place_at(city.x, city.z, 0.0)

        salida = next((s for s in self.ctx.roads.segments
                       if s.a_id == city.id or s.b_id == city.id), None)
        if salida is not None:
            if salida.a_id == city.id:
                truck.face_towards(salida.bx, salida.bz)
            else:
                truck.face_towards(salida.ax, salida.az)

    def _ensure_clear_spawn(self) -> None:
        from domain.collision import find_clear_spawn
        truck = self.ctx.truck
        x, z = find_clear_spawn(self.ctx.collision, truck.x, truck.z, truck.heading)
        if (x, z) != (truck.x, truck.z):
            truck.place_at(x, z, truck.heading)

    def _resume(self) -> None:
        """Callback de la pausa. Existe para que el panel no toque la escena."""

    def _save_game(self) -> None:
        if self.app.saves.save(self.ctx):
            self.ctx.bus.emit(Events.NOTIFY, text=t("Partida guardada"), kind="good")

    # ------------------------------------------------------------------
    def _check_stuck(self, **_) -> None:
        """
        Sin gasolina y sin dinero para repostar sería un bloqueo permanente.
        Se da un remolque gratuito hasta la gasolinera más cercana: el jugador
        pierde tiempo, no la partida.
        """
        ctx = self.ctx
        _, price, _ = ctx.nearest_refuel()
        if ctx.state.money < price * 5:
            name, x, z, _ = min(
                ctx.content.refuel_points(),
                key=lambda p: (p[1] - ctx.truck.x) ** 2 + (p[2] - ctx.truck.z) ** 2)
            ctx.truck.place_at(x, z + 12, 0.0)
            ctx.state.fuel = min(ctx.state.max_fuel, 12.0)
            ctx.bus.emit(Events.NOTIFY,
                         text=t("Grúa gratuita hasta {sitio} (+12 L)", sitio=name), kind="warn")

    # ------------------------------------------------------------------
    def on_exit(self) -> None:
        # Guardado automático al salir: el original perdía todo el progreso.
        self.app.saves.save(self.ctx)

        self.ctx.bus.off(Events.FUEL_EMPTY, self._game_over_sub)
        self.systems.stop()

        self.hud.destroy()
        for panel in self.panels:
            panel.destroy()
        destroy(self.truck_view)
        self.world.set_target(None)

        self.ctx.ui_blocking = False
        self.app.ctx = None
