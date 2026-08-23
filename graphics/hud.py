from ursina import *
from data.cities import CITIES_INFO


class HUD:
    """Interfaz 2D superpuesta: dinero, combustible, trabajo, velocímetro y minimapa."""

    # Rango aproximado del mundo en X y Z
    _WORLD_MIN = -550
    _WORLD_MAX =  550

    def __init__(self, state):
        self.state = state
        self._bars  = {}   # name -> (bg Entity, fill Entity)
        self._build_panel()
        self._build_minimap()
        self._build_speedometer()
        self._build_instructions()

    # ------------------------------------------------------------------
    # Construcción
    # ------------------------------------------------------------------
    def _build_panel(self):
        # Fondo HUD superior-izquierdo
        Entity(parent=camera.ui, model='quad',
               color=color.rgba(0, 0, 0, 190),
               scale=(0.42, 0.30), position=(-0.74, 0.40))

        self.money_text = Text(parent=camera.ui, text='$ 500',
                               position=(-0.92, 0.50), scale=1.8,
                               color=color.yellow)

        # Barras (combustible, mantenimiento, tiempo)
        bar_defs = [
            ("fuel",   "FUEL",  color.lime,   0.42),
            ("maint",  "COND",  color.orange, 0.35),
            ("timer",  "TIEMPO",color.cyan,   0.28),
        ]
        for key, label, col, y in bar_defs:
            Text(parent=camera.ui, text=label,
                 position=(-0.92, y), scale=1.3, color=color.white)
            bg = Entity(parent=camera.ui, model='quad',
                        color=color.rgb(60, 60, 60),
                        scale=(0.28, 0.022), position=(-0.68, y + 0.005))
            fill = Entity(parent=camera.ui, model='quad',
                          color=col, scale=(0.28, 0.022),
                          position=(-0.68, y + 0.005))
            self._bars[key] = (bg, fill)

        # Texto de trabajo
        self.job_text   = Text(parent=camera.ui, text='',
                               position=(-0.92, 0.21), scale=1.25, color=color.cyan)
        self.reward_text = Text(parent=camera.ui, text='',
                                position=(-0.92, 0.165), scale=1.2, color=color.white)

    def _build_minimap(self):
        mm_x, mm_y, mm_s = 0.80, -0.34, 0.22
        # Fondo
        Entity(parent=camera.ui, model='quad',
               color=color.rgba(0, 0, 0, 200),
               scale=(mm_s, mm_s), position=(mm_x, mm_y))
        # Borde
        Entity(parent=camera.ui, model='quad',
               color=color.rgba(200, 200, 200, 150),
               scale=(mm_s + 0.008, mm_s + 0.008),
               position=(mm_x, mm_y))
        Entity(parent=camera.ui, model='quad',
               color=color.rgba(0, 0, 0, 200),
               scale=(mm_s, mm_s), position=(mm_x, mm_y))

        Text(parent=camera.ui, text='MAP',
             position=(mm_x - 0.04, mm_y + mm_s/2 + 0.012),
             scale=1.2, color=color.light_gray)

        self._mm_cfg = (mm_x, mm_y, mm_s)
        self._city_dots = {}
        for name, info in CITIES_INFO.items():
            wx, _, wz = info["pos"]
            cx, cy = self._world_to_mm(wx, wz)
            c = info["color"]
            dot = Entity(parent=camera.ui, model='quad',
                         color=color.rgb(int(c[0]*255), int(c[1]*255), int(c[2]*255)),
                         scale=(0.014, 0.014), position=(cx, cy))
            Text(parent=camera.ui, text=name[0],
                 position=(cx + 0.008, cy + 0.004),
                 scale=0.9, color=color.white)
            self._city_dots[name] = dot

        self.truck_dot = Entity(parent=camera.ui, model='quad',
                                color=color.white,
                                scale=(0.016, 0.016),
                                position=(mm_x, mm_y))

    def _build_speedometer(self):
        Entity(parent=camera.ui, model='quad',
               color=color.rgba(0, 0, 0, 180),
               scale=(0.22, 0.08), position=(0.78, -0.44))
        self.speed_text = Text(parent=camera.ui, text='0 km/h',
                               position=(0.68, -0.43), scale=1.9,
                               color=color.white)

    def _build_instructions(self):
        Text(parent=camera.ui,
             text='W/S: acelerar/frenar  |  A/D: girar  |  R: reparar (en ciudad)  |  B: tienda  |  ESC: salir',
             position=(-0.60, -0.49), scale=1.05, color=color.light_gray)

    # ------------------------------------------------------------------
    # Actualización cada frame
    # ------------------------------------------------------------------
    def refresh(self, truck=None):
        s = self.state
        self.money_text.text = f'$ {s.money:,}'

        # Barras
        self._set_bar("fuel",  s.fuel / s.max_fuel)
        self._set_bar("maint", s.maintenance / s.max_maintenance)

        job = s.current_job
        if job:
            pct = job["timer"] / job["max_timer"]
            self._set_bar("timer", pct)
            self._bars["timer"][1].color = (
                color.lime if pct > 0.5 else color.yellow if pct > 0.25 else color.red
            )
            self.job_text.text   = f'{job["cargo"]["name"]}: {job["start"]} -> {job["end"]}'
            self.reward_text.text = f'Tiempo: {job["timer"]:.0f}s  |  Premio: ${job["reward"]}'
        else:
            self._set_bar("timer", 0)
            self.job_text.text    = ''
            self.reward_text.text = ''

        # Velocímetro
        if truck:
            kmh = int(abs(truck.speed) * 3.6)
            self.speed_text.text = f'{kmh} km/h'
            # Minimap truck dot
            tx, ty = self._world_to_mm(truck.x, truck.z)
            self.truck_dot.x = tx
            self.truck_dot.y = ty

        # Resaltar ciudad de entrega en minimap
        if job:
            for name, dot in self._city_dots.items():
                dot.scale = Vec3(0.020, 0.020, 1) if name in (job["start"], job["end"]) \
                            else Vec3(0.014, 0.014, 1)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _set_bar(self, key, pct):
        pct = max(0.0, min(1.0, pct))
        _, fill = self._bars[key]
        max_w = 0.28
        fill.scale_x = max_w * pct
        # Alinear al borde izquierdo de la barra
        bg_x = self._bars[key][0].x
        fill.x = bg_x - (max_w - fill.scale_x) / 2

    def _world_to_mm(self, wx, wz):
        mm_x, mm_y, mm_s = self._mm_cfg
        u = (wx - self._WORLD_MIN) / (self._WORLD_MAX - self._WORLD_MIN)
        v = (wz - self._WORLD_MIN) / (self._WORLD_MAX - self._WORLD_MIN)
        return mm_x + (u - 0.5) * mm_s, mm_y + (v - 0.5) * mm_s
