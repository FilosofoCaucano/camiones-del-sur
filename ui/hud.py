"""
Tablero
=======
Dinero, combustible, estado, encargo, velocímetro, minimapa y avisos.

El tablero **solo lee**: no muta el estado ni decide reglas. Se entera de lo
que pasa por el bus de eventos.

Las piezas de la izquierda cuelgan de un ancla en el borde izquierdo de la
ventana y las de la derecha, de otra en el derecho. Así nada queda cortado en
una pantalla cuadrada ni flotando en medio de una muy ancha.

El minimapa va con el norte arriba y lleva rosa de los vientos. Las medidas
están en fracciones del alto de la ventana.
"""
from __future__ import annotations

import math

from ursina import Entity, Mesh, Vec3, camera, color, destroy, window

from content.loader import Content
from core.context import GameContext
from core.events import Events
from core.idiomas import t
from core.mathutils import dist2d, money
from ui import theme
from world import palette as P

NOTIFY_COLORS = {
    "good": theme.GREEN,
    "warn": theme.GOLD,
    "bad": theme.RED,
    "info": theme.BLUE,
}
MARGIN = 0.025
HELP_DISTANCE = 90.0         # metros que se rueda antes de esconder la ayuda


class HUD:

    def __init__(self, ctx: GameContext):
        self.ctx = ctx
        # Metros del centro al borde del minimapa: lo que haga falta para que quepan todos los pueblos.
        self._mm_range = max(470.0, *(max(abs(c.x), abs(c.z)) + 50.0 for c in ctx.content.city_list()))
        self.root = Entity(parent=camera.ui, name="hud_root")
        self.left = Entity(parent=self.root)
        self.right = Entity(parent=self.root)
        self._bars: dict[str, tuple[Entity, float, float]] = {}
        self._notifications: list[list] = []
        self._aspect = 0.0
        self._prompt_text = None
        self._start = ctx.truck.distance_travelled

        self._build_wallet()
        self._build_job()
        self._build_minimap()
        self._build_speedometer()
        self._build_network()
        self._build_prompt()
        self._build_help()
        self._anchor()

        self._sub_notify = ctx.bus.on(Events.NOTIFY, self.notify)

    def destroy(self) -> None:
        self.ctx.bus.off(Events.NOTIFY, self._sub_notify)
        destroy(self.root)

    def _anchor(self) -> None:
        """Pega las dos columnas a los bordes, también si cambian el tamaño."""
        if abs(window.aspect_ratio - self._aspect) > 1e-3:
            self._aspect = window.aspect_ratio
            self.left.x = -self._aspect / 2 + MARGIN
            self.right.x = self._aspect / 2 - MARGIN
            # La ayuda se corre para no quedar debajo del velocímetro.
            libre = self.right.x - self.mm_s - 0.022 - 0.235 - 0.02
            self.help.x = min(-0.13, libre - self.help_width / 2)

    # ------------------------------------------------------------------
    # Piezas
    # ------------------------------------------------------------------
    def _make_bar(self, parent, key, x, y, w, h) -> None:
        """Barra que crece desde la izquierda."""
        Entity(parent=parent, model="quad", color=theme.TRACK, scale=(w, h),
               position=(x + w / 2, y, -0.01))
        fill = Entity(parent=parent, model="quad", color=theme.GREEN, scale=(w, h),
                      position=(x, y, -0.02), origin=(-0.5, 0))
        self._bars[key] = (fill, w, h)

    def _set_bar(self, key: str, pct: float, tint=None) -> None:
        fill, w, _ = self._bars[key]
        fill.scale_x = max(1e-4, w * max(0.0, min(1.0, pct)))
        if tint is not None:
            fill.color = tint

    # ------------------------------------------------------------------
    def _build_wallet(self) -> None:
        w, h, m = 0.43, 0.205, 0.024
        c = Entity(parent=self.left, position=(0, 0.5 - MARGIN, 0))
        theme.card(c, 0, 0, w, h)
        self.money_text = theme.text(c, "$0", m, -0.043, 2.1, theme.TITLE)
        self._labels = {}
        for key, nombre, y in (("fuel", "Gasolina", -0.096), ("cond", "Estado", -0.150)):
            theme.text(c, t(nombre), m, y, 1.0, theme.BOLD)
            self._labels[key] = theme.text(c, "", w - m, y, 1.0, tint=theme.MUTED, align="right")
            self._make_bar(c, key, m, y - 0.024, w - 2 * m, 0.014)

    def _build_job(self) -> None:
        w, h, m = 0.43, 0.190, 0.024
        c = Entity(parent=self.left, position=(0, 0.5 - MARGIN - 0.205 - 0.026, 0))
        theme.card(c, 0, 0, w, h)
        self.job_title = theme.text(c, "", m, -0.034, 1.12, theme.BOLD, theme.BLUE)
        self.job_route = theme.text(c, "", m, -0.070, 1.05)
        self.job_info = theme.text(c, "", m, -0.103, 1.0, tint=theme.MUTED)
        self._make_bar(c, "time", m, -0.130, w - 2 * m, 0.012)
        self.job_dist = theme.text(c, "", m + 0.034, -0.160, 1.0, theme.BOLD)
        self.job_time = theme.text(c, "", w - m, -0.160, 1.0, theme.BOLD, align="right")
        self.job_arrow = Entity(parent=c, position=(m + 0.010, -0.160, -0.02), color=theme.BLUE,
                                scale=0.026, model=_arrow())

    def _build_minimap(self) -> None:
        s = self.mm_s = 0.30
        c = self.mm = Entity(parent=self.right, position=(-s, -0.5 + MARGIN + s, 0))
        theme.card(c, 0, 0, s, s)
        self.mm_x, self.mm_y = s / 2, -s / 2
        fondo = Entity(parent=c, model="quad", scale=(s - 0.018, s - 0.018),
                       position=(self.mm_x, self.mm_y, -0.005), color=theme.rgb((206, 222, 176)))
        # El mar: el Caribe arriba o el Pacífico a la izquierda.
        norte = self.ctx.content.sea == "north"
        Entity(parent=c, model="quad", scale=(s - 0.018, 0.020) if norte else (0.012, s - 0.018),
               position=(self.mm_x, -0.019, -0.006) if norte else (0.015, self.mm_y, -0.006),
               color=theme.rgb((130, 196, 214)))
        del fondo

        content: Content = self.ctx.content
        for a_id, b_id in content.routes:
            a, b = content.city(a_id), content.city(b_id)
            ax, ay = self._to_mm(a.x, a.z)
            bx, by = self._to_mm(b.x, b.z)
            dx, dy = bx - ax, by - ay
            largo, giro = math.hypot(dx, dy), -math.degrees(math.atan2(dy, dx))
            for grosor, tono, z in ((0.0075, theme.WHITE, -0.010),
                                    (0.0045, theme.rgb(P.ASPHALT), -0.012)):
                Entity(parent=c, model="quad", color=tono, scale=(largo, grosor),
                       position=((ax + bx) / 2, (ay + by) / 2, z), rotation_z=giro)

        for st in content.stations.values():
            x, y = self._to_mm(st.x, st.z)
            Entity(parent=c, model="quad", color=theme.rgb(P.RED_TILE), scale=(0.0095, 0.0095),
                   position=(x, y, -0.015), rotation_z=45)

        for city in content.city_list():
            x, y = self._to_mm(city.x, city.z)
            Entity(parent=c, model="circle", color=theme.WHITE, scale=0.0215,
                   position=(x, y, -0.016))
            Entity(parent=c, model="circle", color=color.rgb(*city.color), scale=0.0155,
                   position=(x, y, -0.018))

        for city, (x, y) in zip(content.city_list(), self._label_spots(content)):
            theme.text(c, city.name, x, y, 0.74, theme.BOLD, align="center", z=-0.03)

        theme.text(c, "N", s - 0.026, -s + 0.028, 0.95, theme.TITLE, theme.RED, align="center",
                   z=-0.03)
        Entity(parent=c, model=_arrow(), color=theme.RED, scale=0.017,
               position=(s - 0.026, -s + 0.050, -0.03))

        self.target_marker = Entity(parent=c, model="circle", color=theme.GOLD, scale=0.034,
                                    position=(0, 0, -0.014), enabled=False)
        self.truck_dot = Entity(parent=c, position=(self.mm_x, self.mm_y, -0.04))
        Entity(parent=self.truck_dot, model=_arrow(), color=theme.WHITE, scale=0.034)
        Entity(parent=self.truck_dot, model=_arrow(), color=theme.BLUE, scale=0.024, z=-0.001)

    def _build_speedometer(self) -> None:
        w, h, m = 0.235, 0.112, 0.020
        c = Entity(parent=self.right,
                   position=(-self.mm_s - 0.022 - w, -0.5 + MARGIN + h, 0))
        self.speed_card = theme.card(c, 0, 0, w, h)
        self.speed_text = theme.text(c, "0", 0.158, -0.046, 2.9, theme.TITLE, align="right")
        theme.text(c, "km/h", 0.167, -0.070, 0.95, tint=theme.MUTED)
        self.gear = theme.card(c, w - m - 0.040, -0.016, 0.036, 0.036, tint=theme.BLUE,
                               drop=0, radius=0.008, z=-0.01)
        self.gear_text = theme.text(self.gear, "N", 0, 0, 1.15, theme.TITLE, theme.WHITE,
                                    align="center")
        self.surface_text = theme.text(c, "", m, -0.092, 0.92, theme.BOLD)

    def _build_network(self) -> None:
        """Las 16 neuronas del piloto, encima del velocímetro. Se prenden según lo que piensa."""
        w, h, m = 0.235, 0.088, 0.020
        self.net = Entity(parent=self.right, enabled=False,
                          position=(-self.mm_s - 0.022 - w, -0.5 + MARGIN + 0.112 + 0.026 + h, 0))
        theme.card(self.net, 0, 0, w, h, tint=theme.NIGHT, edge=theme.rgb((6, 16, 54)))
        theme.text(self.net, t("Maneja la red"), m, -0.024, 0.95, theme.BOLD, theme.WHITE)
        paso = (w - 2 * m) / 8
        self.neurons = [Entity(parent=self.net, model="circle", scale=0.0145, z=-0.02,
                               x=m + paso * (i % 8 + 0.5), y=-0.047 - 0.022 * (i // 8))
                        for i in range(16)]

    def _update_network(self) -> None:
        self.net.enabled = self.ctx.auto and self.ctx.piloto is not None
        if self.net.enabled:
            for punto, v in zip(self.neurons, self.ctx.piloto.red.neuronas):
                # Dorado si dice que sí, azul claro si dice que no, apagado si le da igual.
                tono = (255, 205, 74) if v > 0 else (112, 176, 255)
                punto.color = theme.rgb(tuple(38 + (k - 38) * min(1.0, abs(v)) for k in tono))

    def _build_prompt(self) -> None:
        """Qué se puede hacer donde estás parado."""
        self.prompt = Entity(parent=self.root, position=(0, -0.335), enabled=False)

    def _build_help(self) -> None:
        self.help = Entity(parent=self.root, position=(-0.13, -0.5 + MARGIN + 0.052))
        filas = (t("W acelerar    S frenar    A y D girar    Mayús freno de mano"),
                 t("J encargos    I piloto automático    C cámara    P foto    F5 guardar    Esc pausa"))
        w = self.help_width = max(theme.text_width(f, theme.REGULAR, 0.95) for f in filas) + 0.05
        theme.card(self.help, -w / 2, 0.052, w, 0.078, tint=theme.NIGHT,
                   edge=theme.rgb((6, 16, 54)))
        for i, f in enumerate(filas):
            theme.text(self.help, f, 0, 0.029 - i * 0.031, 0.95, tint=theme.WHITE, align="center")

    # ------------------------------------------------------------------
    # Minimapa: norte arriba
    # ------------------------------------------------------------------
    def _to_mm(self, wx: float, wz: float) -> tuple[float, float]:
        # Z negativo es norte, y en pantalla el norte va arriba: de ahí el
        # signo negativo.
        half = self.mm_s / 2 - 0.014
        u = max(-1.0, min(1.0, wx / self._mm_range))
        v = max(-1.0, min(1.0, -wz / self._mm_range))
        return self.mm_x + u * half, self.mm_y + v * half

    def _label_spots(self, content: Content) -> list[tuple[float, float]]:
        """
        Dónde escribir el nombre de cada ciudad: arriba, abajo o a un lado de
        su punto, lo que quede más lejos de las carreteras y de los demás.
        """
        puntos = [self._to_mm(c.x, c.z) for c in content.city_list()]
        for a_id, b_id in content.routes:
            a = self._to_mm(content.city(a_id).x, content.city(a_id).z)
            b = self._to_mm(content.city(b_id).x, content.city(b_id).z)
            puntos += [(a[0] + (b[0] - a[0]) * i / 24, a[1] + (b[1] - a[1]) * i / 24)
                       for i in range(25)]

        sitios = []
        for city in content.city_list():
            x, y = self._to_mm(city.x, city.z)
            w = theme.text_width(city.name, theme.BOLD, 0.74) / 2
            mejor, nota = (x, y - 0.022), -1.0
            for cx, cy in ((x + w + 0.014, y), (x - w - 0.014, y), (x, y - 0.023), (x, y + 0.023),
                           (x + w, y - 0.020), (x - w, y - 0.020)):
                if not (0.014 < cx - w and cx + w < self.mm_s - 0.014
                        and -self.mm_s + 0.02 < cy < -0.036):
                    continue
                # Distancia de cada punto al rectángulo que ocupa el nombre.
                libre = min(math.hypot(max(0.0, abs(px - cx) - w), max(0.0, abs(py - cy) - 0.008))
                            for px, py in puntos)
                if libre > nota + 1e-6:
                    mejor, nota = (cx, cy), libre
            sitios.append(mejor)
            puntos += [(mejor[0] + w * k, mejor[1]) for k in (-1, -0.5, 0, 0.5, 1)]
        return sitios

    # ------------------------------------------------------------------
    # Avisos
    # ------------------------------------------------------------------
    def notify(self, text: str, kind: str = "info", **_) -> None:
        w, h = theme.text_width(text, theme.BOLD, 1.15) + 0.075, 0.056
        # Centrado, o corrido a la derecha si la ventana es angosta.
        borde = -self._aspect / 2 + MARGIN + 0.43 + 0.02
        aviso = Entity(parent=self.root, position=(max(0.0, borde + w / 2), 0.53, -0.1))
        theme.card(aviso, -w / 2, h / 2, w, h)
        Entity(parent=aviso, model="circle", scale=0.016, color=NOTIFY_COLORS.get(kind, theme.BLUE),
               position=(-w / 2 + 0.024, 0, -0.01))
        theme.text(aviso, text, 0.012, 0.0, 1.15, theme.BOLD, align="center")
        self._notifications.append([aviso, 3.2])
        while len(self._notifications) > 4:
            destroy(self._notifications.pop(0)[0])

    def _update_notifications(self, dt: float) -> None:
        for entry in self._notifications:
            entry[1] -= dt
        for entry in [e for e in self._notifications if e[1] <= 0]:
            self._notifications.remove(entry)
            destroy(entry[0])
        # El más nuevo arriba; los demás bajan sin saltos.
        for i, (aviso, queda) in enumerate(reversed(self._notifications)):
            meta = 0.43 - i * 0.072 + (0.12 * (1 - queda / 0.25) if queda < 0.25 else 0.0)
            aviso.y += (meta - aviso.y) * min(1.0, dt * 14)

    # ------------------------------------------------------------------
    # Refresco
    # ------------------------------------------------------------------
    def update(self, dt: float, service_point=None) -> None:
        state = self.ctx.state
        self._anchor()
        self._put(self.money_text, money(state.money))

        f = state.fuel_fraction
        self._set_bar("fuel", f, theme.GREEN if f > 0.35 else theme.GOLD if f > 0.15 else theme.RED)
        self._put(self._labels["fuel"], t("{hay} de {cabe} L", hay=f"{state.fuel:.0f}",
                                          cabe=f"{state.max_fuel:.0f}"))

        c = state.condition_fraction
        self._set_bar("cond", c, theme.TEAL if c > 0.6 else theme.GOLD if c > 0.3 else theme.RED)
        self._put(self._labels["cond"], t("{n} %", n=f"{c * 100:.0f}"))

        self._update_job()
        self._update_speed()
        self._update_network()
        self._update_minimap()
        self._update_prompt(service_point)
        self._update_notifications(dt)

        if self.help.enabled and (self.ctx.truck.distance_travelled - self._start > HELP_DISTANCE):
            self.help.enabled = False

    @staticmethod
    def _put(label, content: str) -> None:
        """Rehacer un texto cuesta; solo se hace si cambió."""
        if label.text != content:
            label.text = content

    def _update_job(self) -> None:
        ctx = self.ctx
        job = ctx.state.current_job
        self.job_arrow.enabled = job is not None
        self.target_marker.enabled = job is not None

        if job is None:
            self._put(self.job_title, t("Sin encargo"))
            self._put(self.job_route, t("Pulsa J para escoger uno"))
            for label in (self.job_info, self.job_dist, self.job_time):
                self._put(label, "")
            self._set_bar("time", 0.0)
            return

        start = ctx.content.city(job.start_city)
        end = ctx.content.city(job.end_city)
        self._put(self.job_info, t("{n} toneladas, paga {precio}", n=f"{job.weight:.0f}",
                                  precio=money(job.reward)))
        carga = t(job.cargo_name)

        if not job.picked_up:
            self._put(self.job_title, t("Recoge: {carga}", carga=carga))
            self._put(self.job_route, t("En la plaza de {ciudad}", ciudad=start.name))
            self._put(self.job_time, "")
            self._set_bar("time", 1.0, theme.TRACK)
            meta, ciudad = job.start_pos, start
        else:
            self._put(self.job_title, t("Entrega: {carga}", carga=carga))
            self._put(self.job_route, t("De {origen} a {destino}", origen=start.name,
                                           destino=end.name))
            self._put(self.job_time, f"{max(0.0, job.timer):.0f} s")
            pct = job.time_fraction
            self._set_bar("time", pct, theme.GREEN if pct > 0.5
                          else theme.GOLD if pct > 0.2 else theme.RED)
            meta, ciudad = job.end_pos, end

        truck = ctx.truck
        falta = dist2d(truck.x, truck.z, meta[0], meta[2])
        self._put(self.job_dist, t("a {n} m", n=f"{falta:.0f}"))
        rumbo = math.degrees(math.atan2(meta[0] - truck.x, meta[2] - truck.z))
        self.job_arrow.rotation_z = rumbo - truck.heading
        x, y = self._to_mm(ciudad.x, ciudad.z)
        self.target_marker.position = Vec3(x, y, -0.014)

    def _update_speed(self) -> None:
        truck = self.ctx.truck
        self._put(self.speed_text, f"{truck.speed_kmh:.0f}")

        marcha, tono = (("D", theme.BLUE) if truck.speed > 0.5
                        else ("R", theme.RED) if truck.speed < -0.5 else ("N", theme.MUTED))
        self._put(self.gear_text, marcha)
        self.gear.face.color = tono

        if self.ctx.mods.on_road:
            self._put(self.surface_text, t("En la vía"))
            self.surface_text.color = theme.MUTED
        else:
            self._put(self.surface_text, t("Fuera de la vía"))
            self.surface_text.color = theme.RED

    def _update_minimap(self) -> None:
        truck = self.ctx.truck
        x, y = self._to_mm(truck.x, truck.z)
        self.truck_dot.position = Vec3(x, y, -0.04)
        # Rumbo 0 es el sur del mapa (+Z), que en pantalla queda abajo.
        self.truck_dot.rotation_z = 180.0 - truck.heading

    def _update_prompt(self, service_point) -> None:
        partes = []
        if service_point is not None:
            state = self.ctx.state
            if service_point.can_refuel:
                cost = state.refuel_cost(service_point.fuel_price)
                if cost > 0:
                    partes.append(("F", t("Repostar {precio}", precio=money(cost))))
            if service_point.can_repair:
                cost = state.repair_cost()
                if cost > 0:
                    partes.append(("R", t("Reparar {precio}", precio=money(cost))))
            if service_point.can_shop:
                partes.append(("T", t("Taller")))
            if state.current_job is None:
                partes.append(("J", t("Encargos")))

        clave = (service_point.name, tuple(partes)) if partes else None
        if clave == self._prompt_text:
            return
        self._prompt_text = clave
        for hijo in list(self.prompt.children):
            destroy(hijo)
        self.prompt.enabled = clave is not None
        if clave is None:
            return

        nombre, talla = service_point.name, 1.05
        tecla, hueco = 0.034, 0.030
        anchos = [tecla + 0.012 + theme.text_width(dicho, theme.REGULAR, talla)
                  for _, dicho in partes]
        titulo = theme.text_width(nombre, theme.TITLE, 1.2)
        w = titulo + sum(anchos) + hueco * len(partes) + 0.05
        theme.card(self.prompt, -w / 2, 0.034, w, 0.068)
        x = -w / 2 + 0.025
        theme.text(self.prompt, nombre, x, 0, 1.2, theme.TITLE)
        x += titulo + hueco
        for (letra, texto), ancho in zip(partes, anchos):
            theme.card(self.prompt, x, tecla / 2, tecla, tecla, tint=theme.GOLD,
                       edge=theme.DARK_GOLD, radius=0.007, drop=0.004, z=-0.02)
            theme.text(self.prompt, letra, x + tecla / 2, 0, 1.0, theme.TITLE, align="center",
                       z=-0.03)
            theme.text(self.prompt, texto, x + tecla + 0.012, 0, talla)
            x += ancho + hueco


# ----------------------------------------------------------------------
def _arrow() -> Mesh:
    """Flecha hacia arriba, como la de un navegador."""
    return Mesh(vertices=[(0, 0.5, 0), (0.40, -0.5, 0), (0, -0.26, 0), (-0.40, -0.5, 0)],
                triangles=[0, 2, 1, 0, 3, 2], mode="triangle")
