"""
HUD
===
Dinero, combustible, condición, encargo, velocímetro, minimapa y avisos.

El HUD **solo lee**: no muta el estado ni decide reglas. Se entera de lo que
pasa por el bus de eventos. En el original la tienda mutaba directamente
`truck.max_speed` y el HUD leía `state` y `truck` a la vez; aquí cada pieza
tiene un único sentido de dependencia.

Arreglos concretos:
  - Colores con `rgb32/rgba32`. Los alfa del original (190, 200, 235) se
    salían de rango en ursina 8 y los paneles salían negro opaco.
  - El minimapa ahora es **norte arriba** y lleva rosa de los vientos. Antes
    salía espejado: Barranquilla (costa caribe, norte) aparecía abajo y Cali
    arriba.
  - Avisos en pantalla. Antes reparabas o entregabas y no había ninguna
    señal de que hubiese pasado algo.
"""
from __future__ import annotations

from ursina import Entity, Text, Vec2, Vec3, camera, color

from content.loader import Content
from core.context import GameContext
from core.events import Events

NOTIFY_COLORS = {
    "good": color.rgb32(120, 235, 140),
    "warn": color.rgb32(250, 205, 90),
    "bad": color.rgb32(255, 110, 100),
    "info": color.white,
}


class HUD:
    _MM_RANGE = 700.0        # unidades de mundo que abarca el minimapa

    def __init__(self, ctx: GameContext):
        self.ctx = ctx
        self.root = Entity(parent=camera.ui, name="hud_root")
        self._bars: dict[str, tuple[Entity, Entity, float]] = {}
        self._notifications: list[tuple[Text, float]] = []

        self._build_panel()
        self._build_job_panel()
        self._build_minimap()
        self._build_speedometer()
        self._build_prompt()
        self._build_help()

        self._sub_notify = ctx.bus.on(Events.NOTIFY, self.notify)

    def destroy(self) -> None:
        from ursina import destroy
        self.ctx.bus.off(Events.NOTIFY, self._sub_notify)
        destroy(self.root)

    # ------------------------------------------------------------------
    # Construcción
    # ------------------------------------------------------------------
    def _panel(self, x, y, w, h, alpha=195):
        return Entity(parent=self.root, model="quad",
                      color=color.rgba32(12, 14, 22, alpha),
                      scale=(w, h), position=(x, y))

    def _build_panel(self) -> None:
        self._panel(-0.68, 0.38, 0.46, 0.24)

        self.money_text = Text(parent=self.root, text="$ 0",
                               position=(-0.88, 0.46), scale=1.9,
                               color=color.rgb32(255, 215, 90))

        fuel_y, cond_y = 0.395, 0.345
        bar_defs = [
            ("fuel", "GASOLINA", color.rgb32(90, 220, 120), fuel_y),
            ("cond", "ESTADO", color.rgb32(250, 170, 70), cond_y),
        ]
        for key, label, col, y in bar_defs:
            Text(parent=self.root, text=label, position=(-0.88, y + 0.018),
                 scale=0.95, color=color.rgb32(175, 180, 195))
            self._make_bar(key, -0.88, y - 0.008, 0.30, 0.022, col)

        # Va junto a la barra de gasolina, no a la que quedase al salir del
        # bucle de arriba.
        self.fuel_label = Text(parent=self.root, text="",
                               position=(-0.56, fuel_y + 0.018),
                               scale=0.95, color=color.rgb32(175, 180, 195))

    def _make_bar(self, key, x, y, w, h, col) -> None:
        bg = Entity(parent=self.root, model="quad",
                    color=color.rgba32(55, 58, 68, 230),
                    scale=(w, h), position=(x + w / 2, y), origin=(0, 0))
        fill = Entity(parent=self.root, model="quad", color=col,
                      scale=(w, h), position=(x, y), origin=(-0.5, 0))
        self._bars[key] = (bg, fill, w)

    def _set_bar(self, key: str, pct: float, col=None) -> None:
        pct = max(0.0, min(1.0, pct))
        bg, fill, w = self._bars[key]
        # origin=(-0.5, 0) hace que la barra crezca desde la izquierda sola,
        # sin el recolocado manual que hacía el HUD original.
        fill.scale_x = w * pct
        if col is not None:
            fill.color = col

    def _build_job_panel(self) -> None:
        self._panel(-0.68, 0.135, 0.46, 0.20)
        self.job_title = Text(parent=self.root, text="", position=(-0.88, 0.215),
                              scale=1.15, color=color.rgb32(120, 210, 255))
        self.job_route = Text(parent=self.root, text="", position=(-0.88, 0.178),
                              scale=1.0, color=color.white)
        self.job_info = Text(parent=self.root, text="", position=(-0.88, 0.143),
                             scale=0.95, color=color.rgb32(185, 190, 200))
        self._make_bar("time", -0.88, 0.105, 0.30, 0.018,
                       color.rgb32(110, 200, 255))
        self.job_dist = Text(parent=self.root, text="", position=(-0.88, 0.068),
                             scale=0.95, color=color.rgb32(185, 190, 200))

    def _build_minimap(self) -> None:
        self.mm_x, self.mm_y, self.mm_s = 0.72, -0.28, 0.30

        # Marco: un quad ligeramente mayor detrás y el fondo encima. El
        # original apilaba TRES quads en la misma profundidad y dependía del
        # orden de dibujado para que se viese el borde.
        Entity(parent=self.root, model="quad",
               color=color.rgba32(190, 195, 210, 180),
               scale=(self.mm_s + 0.01, self.mm_s + 0.01),
               position=(self.mm_x, self.mm_y), z=0.02)
        Entity(parent=self.root, model="quad",
               color=color.rgba32(14, 18, 28, 225),
               scale=(self.mm_s, self.mm_s),
               position=(self.mm_x, self.mm_y), z=0.01)

        Text(parent=self.root, text="N", scale=1.0,
             color=color.rgb32(220, 225, 240),
             position=(self.mm_x - 0.008, self.mm_y + self.mm_s / 2 - 0.03))

        content: Content = self.ctx.content

        # Carreteras del minimapa
        for a_id, b_id in content.routes:
            a, b = content.city(a_id), content.city(b_id)
            ax, ay = self._to_mm(a.x, a.z)
            bx, by = self._to_mm(b.x, b.z)
            mx, my = (ax + bx) / 2, (ay + by) / 2
            dx, dy = bx - ax, by - ay
            length = (dx * dx + dy * dy) ** 0.5
            import math
            angle = math.degrees(math.atan2(dy, dx))
            Entity(parent=self.root, model="quad",
                   color=color.rgba32(110, 115, 130, 210),
                   scale=(length, 0.004), position=(mx, my),
                   rotation_z=-angle)

        # Gasolineras
        for st in content.stations.values():
            sx, sy = self._to_mm(st.x, st.z)
            Entity(parent=self.root, model="quad",
                   color=color.rgb32(255, 190, 70),
                   scale=(0.009, 0.009), position=(sx, sy), rotation_z=45)

        # Ciudades
        self._city_dots = {}
        for city in content.city_list():
            cx, cy = self._to_mm(city.x, city.z)
            dot = Entity(parent=self.root, model="quad",
                         color=color.rgb(*city.color),
                         scale=(0.014, 0.014), position=(cx, cy))
            Text(parent=self.root, text=city.name[:3], scale=0.75,
                 color=color.rgb32(210, 215, 230),
                 position=(cx + 0.010, cy + 0.006))
            self._city_dots[city.id] = dot

        # Marcadores de recogida y entrega
        self.pickup_marker = Entity(parent=self.root, model="quad",
                                    color=color.rgb32(255, 235, 90),
                                    scale=(0.020, 0.020), rotation_z=45,
                                    enabled=False)
        self.dropoff_marker = Entity(parent=self.root, model="quad",
                                     color=color.rgb32(90, 255, 140),
                                     scale=(0.020, 0.020), rotation_z=45,
                                     enabled=False)

        # El camión: un triángulo que apunta a donde vas.
        self.truck_dot = Entity(parent=self.root, model="quad",
                                color=color.white, scale=(0.011, 0.018),
                                position=(self.mm_x, self.mm_y), z=-0.01)

    def _build_speedometer(self) -> None:
        self._panel(0.72, -0.455, 0.30, 0.075, 205)
        self.speed_text = Text(parent=self.root, text="0", position=(0.64, -0.435),
                               scale=2.2, color=color.white)
        self.speed_unit = Text(parent=self.root, text="km/h", position=(0.72, -0.442),
                               scale=1.0, color=color.rgb32(160, 165, 180))
        self.gear_text = Text(parent=self.root, text="N", position=(0.82, -0.437),
                              scale=1.6, color=color.rgb32(255, 215, 90))
        self.surface_text = Text(parent=self.root, text="", position=(0.62, -0.478),
                                 scale=0.85, color=color.rgb32(160, 165, 180))

    def _build_prompt(self) -> None:
        """Aviso contextual de qué puedes hacer donde estás parado."""
        self.prompt_bg = Entity(parent=self.root, model="quad",
                                color=color.rgba32(12, 14, 22, 215),
                                scale=(0.60, 0.06), position=(0, -0.30),
                                enabled=False)
        self.prompt = Text(parent=self.root, text="", origin=(0, 0),
                           position=(0, -0.30), scale=1.15,
                           color=color.rgb32(255, 235, 150), enabled=False)

    def _build_help(self) -> None:
        Text(parent=self.root,
             text="W/S conducir   A/D girar   SHIFT freno de mano   C cámara   "
                  "F repostar   R reparar   T tienda   J encargos   ESC pausa",
             origin=(0, 0), position=(0, -0.485), scale=0.85,
             color=color.rgb32(150, 155, 170))

    # ------------------------------------------------------------------
    # Minimapa: norte arriba
    # ------------------------------------------------------------------
    def _to_mm(self, wx: float, wz: float) -> tuple[float, float]:
        u = wx / self._MM_RANGE
        # Z negativo es norte, y en pantalla el norte va arriba: de ahí el
        # signo negativo. El original no lo invertía y el mapa salía espejado.
        v = -wz / self._MM_RANGE
        half = self.mm_s / 2
        return (self.mm_x + max(-1.0, min(1.0, u)) * half,
                self.mm_y + max(-1.0, min(1.0, v)) * half)

    # ------------------------------------------------------------------
    # Avisos
    # ------------------------------------------------------------------
    def notify(self, text: str, kind: str = "info", **_) -> None:
        y = 0.34
        t = Text(parent=self.root, text=text, origin=(0, 0),
                 position=(0.05, y), scale=1.2,
                 color=NOTIFY_COLORS.get(kind, color.white))
        self._notifications.append([t, 3.0])
        self._restack()

    def _restack(self) -> None:
        for i, entry in enumerate(self._notifications):
            entry[0].y = 0.34 - i * 0.045

    def _update_notifications(self, dt: float) -> None:
        from ursina import destroy
        alive = []
        for entry in self._notifications:
            entry[1] -= dt
            if entry[1] <= 0:
                destroy(entry[0])
            else:
                if entry[1] < 0.6:
                    # Color hereda de Vec4: admite índice entero pero NO slice,
                    # así que las componentes se toman una a una.
                    c = entry[0].color
                    entry[0].color = color.rgba(c[0], c[1], c[2], entry[1] / 0.6)
                alive.append(entry)
        if len(alive) != len(self._notifications):
            self._notifications = alive
            self._restack()
        else:
            self._notifications = alive

    # ------------------------------------------------------------------
    # Refresco
    # ------------------------------------------------------------------
    def update(self, dt: float, service_point=None) -> None:
        ctx = self.ctx
        state = ctx.state
        truck = ctx.truck

        self.money_text.text = f"$ {state.money:,}"

        # Combustible
        f = state.fuel_fraction
        fuel_col = (color.rgb32(90, 220, 120) if f > 0.35
                    else color.rgb32(250, 205, 90) if f > 0.15
                    else color.rgb32(255, 90, 80))
        self._set_bar("fuel", f, fuel_col)
        self.fuel_label.text = f"{state.fuel:.0f} / {state.max_fuel:.0f} L"

        # Condición
        c = state.condition_fraction
        cond_col = (color.rgb32(120, 210, 255) if c > 0.6
                    else color.rgb32(250, 170, 70) if c > 0.3
                    else color.rgb32(255, 90, 80))
        self._set_bar("cond", c, cond_col)

        self._update_job(dt)
        self._update_speed()
        self._update_minimap()
        self._update_prompt(service_point)
        self._update_notifications(dt)

    def _update_job(self, dt: float) -> None:
        ctx = self.ctx
        job = ctx.state.current_job

        if job is None:
            self.job_title.text = "Sin encargo"
            self.job_route.text = "Pulsa J para ver los disponibles"
            self.job_info.text = ""
            self.job_dist.text = ""
            self._set_bar("time", 0.0)
            self.pickup_marker.enabled = False
            self.dropoff_marker.enabled = False
            return

        start = ctx.content.city(job.start_city)
        end = ctx.content.city(job.end_city)

        if not job.picked_up:
            self.job_title.text = f"RECOGER: {job.cargo_name}"
            self.job_route.text = f"Ve a {start.name}"
            self.job_info.text = f"{job.weight:.0f} t  ·  pago ${job.reward:,}"
            self._set_bar("time", 1.0, color.rgb32(140, 150, 165))
            target = job.start_pos
            self.pickup_marker.enabled = True
            self.dropoff_marker.enabled = False
            px, py = self._to_mm(start.x, start.z)
            self.pickup_marker.position = Vec3(px, py, -0.005)
        else:
            self.job_title.text = f"ENTREGAR: {job.cargo_name}"
            self.job_route.text = f"{start.name}  ->  {end.name}"
            self.job_info.text = (f"{job.weight:.0f} t  ·  pago ${job.reward:,}"
                                  f"  ·  {job.timer:.0f}s")
            pct = job.time_fraction
            tcol = (color.rgb32(110, 220, 140) if pct > 0.5
                    else color.rgb32(250, 205, 90) if pct > 0.2
                    else color.rgb32(255, 90, 80))
            self._set_bar("time", pct, tcol)
            target = job.end_pos
            self.pickup_marker.enabled = False
            self.dropoff_marker.enabled = True
            dx, dy = self._to_mm(end.x, end.z)
            self.dropoff_marker.position = Vec3(dx, dy, -0.005)

        from core.mathutils import dist2d
        d = dist2d(ctx.truck.x, ctx.truck.z, target[0], target[2])
        self.job_dist.text = f"Distancia: {d:.0f} m"

    def _update_speed(self) -> None:
        truck = self.ctx.truck
        self.speed_text.text = f"{truck.speed_kmh:.0f}"

        if truck.speed > 0.5:
            self.gear_text.text = "D"
            self.gear_text.color = color.rgb32(120, 230, 150)
        elif truck.speed < -0.5:
            self.gear_text.text = "R"
            self.gear_text.color = color.rgb32(255, 150, 90)
        else:
            self.gear_text.text = "N"
            self.gear_text.color = color.rgb32(200, 205, 220)

        if self.ctx.mods.on_road:
            self.surface_text.text = "asfalto"
            self.surface_text.color = color.rgb32(150, 160, 175)
        else:
            self.surface_text.text = "fuera de carretera"
            self.surface_text.color = color.rgb32(250, 190, 90)

    def _update_minimap(self) -> None:
        truck = self.ctx.truck
        tx, ty = self._to_mm(truck.x, truck.z)
        self.truck_dot.x = tx
        self.truck_dot.y = ty
        # heading 0 = norte del mundo (+Z), que en el minimapa apunta abajo.
        self.truck_dot.rotation_z = truck.heading + 180.0

    def _update_prompt(self, service_point) -> None:
        if service_point is None:
            self.prompt.enabled = False
            self.prompt_bg.enabled = False
            return

        state = self.ctx.state
        acciones = []
        if service_point.can_refuel:
            cost = state.refuel_cost(service_point.fuel_price)
            if cost > 0:
                acciones.append(f"[F] Repostar ${cost}")
        if service_point.can_repair:
            cost = state.repair_cost()
            if cost > 0:
                acciones.append(f"[R] Reparar ${cost}")
        if service_point.can_shop:
            acciones.append("[T] Taller")
        if state.current_job is None:
            acciones.append("[J] Encargos")

        if not acciones:
            self.prompt.enabled = False
            self.prompt_bg.enabled = False
            return

        self.prompt.text = f"{service_point.name}   " + "   ".join(acciones)
        self.prompt.enabled = True
        self.prompt_bg.enabled = True
