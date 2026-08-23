from ursina import *


class ShopUI:
    """Panel de tienda superpuesto en pantalla. Se muestra/oculta con toggle()."""

    def __init__(self, state, truck, cam_ctrl):
        self.state    = state
        self.truck    = truck
        self.cam_ctrl = cam_ctrl
        self._widgets = []
        self._build()
        self._set_visible(False)

    def _build(self):
        # Fondo
        panel = Entity(parent=camera.ui, model='quad',
                       color=color.rgba(18, 18, 45, 235),
                       scale=(0.72, 0.60), position=(0, 0))
        self._widgets.append(panel)

        title = Text(parent=camera.ui, text='TIENDA DE MEJORAS',
                     position=(-0.19, 0.24), scale=2.2, color=color.yellow)
        self._widgets.append(title)

        subtitle = Text(parent=camera.ui,
                        text='Presiona ESPACIO o B para cerrar',
                        position=(-0.20, 0.17), scale=1.3, color=color.light_gray)
        self._widgets.append(subtitle)

        upgrade_defs = [
            ("capacity",        "Capacidad de carga  +10 t",    "Lleva más mercancía por viaje."),
            ("speed",           "Velocidad máxima  +5 u/s",     "El camión alcanza mayor velocidad."),
            ("fuel_efficiency", "Eficiencia de combustible",    "Reduce el consumo de gasolina."),
        ]

        self._buttons = []
        for i, (key, label, desc) in enumerate(upgrade_defs):
            y = 0.05 - i * 0.13

            btn = Button(parent=camera.ui,
                         text='',
                         model='quad',
                         color=color.rgb(45, 45, 70),
                         highlight_color=color.rgb(70, 70, 110),
                         scale=(0.62, 0.10),
                         position=(0, y))
            btn_label = Text(parent=camera.ui, text=label,
                             position=(-0.29, y + 0.025), scale=1.5, color=color.white)
            btn_desc  = Text(parent=camera.ui, text=desc,
                             position=(-0.29, y - 0.008), scale=1.1, color=color.light_gray)
            self._price_texts = getattr(self, '_price_texts', [])
            price_txt = Text(parent=camera.ui, text='',
                             position=(0.18, y + 0.01), scale=1.4, color=color.lime)
            self._price_texts.append((key, price_txt))

            btn.on_click = Func(self._buy, key)
            self._widgets += [btn, btn_label, btn_desc, price_txt]
            self._buttons.append((key, btn))

        # Botón reparar camión
        y = 0.05 - 3 * 0.13
        repair_btn = Button(parent=camera.ui,
                            text='Reparar camión (costo: $50)',
                            model='quad',
                            color=color.rgb(70, 30, 30),
                            highlight_color=color.rgb(110, 50, 50),
                            scale=(0.62, 0.09),
                            position=(0, y))
        repair_btn.on_click = Func(self.state.repair_truck)
        self._widgets.append(repair_btn)

    def _buy(self, key):
        s   = self.state
        upg = s.upgrades[key]
        if s.money < upg['cost']:
            return
        s.money -= upg['cost']
        upg['level'] += 1
        upg['cost']  = int(upg['cost'] * 1.6)   # sube de precio con cada nivel

        if key == 'capacity':
            s.truck_capacity += upg['increment']
        elif key == 'speed':
            self.truck.max_speed += upg['increment']
        elif key == 'fuel_efficiency':
            s.fuel_consumption = max(0.001, s.fuel_consumption - upg['reduction'])

    def refresh_prices(self):
        """Actualiza los textos de precio (llamar en update cuando el shop está abierto)."""
        for key, txt in self._price_texts:
            cost = self.state.upgrades[key]['cost']
            can  = self.state.money >= cost
            txt.text  = f'$ {cost}'
            txt.color = color.lime if can else color.red

    def toggle(self):
        if self.state.mode == "playing":
            self.state.mode = "shop"
            self._set_visible(True)
            self.cam_ctrl.unlock_mouse()
        else:
            self.state.mode = "playing"
            self._set_visible(False)
            self.cam_ctrl.lock_mouse()

    def _set_visible(self, v):
        for w in self._widgets:
            w.enabled = v
