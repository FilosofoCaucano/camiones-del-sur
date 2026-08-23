"""
Taller / tienda de mejoras
==========================
Construye la lista de mejoras **desde el contenido**, no a mano.

En el original las tres mejoras estaban escritas en una lista dentro del
código de la UI, y comprar mutaba directamente `truck.max_speed` desde el
panel. Añadir una cuarta mejora obligaba a tocar la UI, el estado y la
física. Ahora se añade una entrada en `content/data/upgrades.json` y aparece
sola, con su nivel, su precio y su tope.
"""
from __future__ import annotations

from ursina import Button, Entity, Func, Text, color

from ui.panel import Panel


class ShopPanel(Panel):
    title = "TALLER"
    width = 0.98
    height = 0.80

    def build(self) -> None:
        self.rows = []
        upgrades = self.ctx.content.upgrade_list()

        top = self.height / 2 - 0.16
        row_h = 0.088

        for i, upg in enumerate(upgrades):
            y = top - i * row_h

            btn = Button(parent=self.body, model="quad",
                         color=color.rgba32(38, 44, 66, 255),
                         highlight_color=color.rgba32(58, 70, 105, 255),
                         pressed_color=color.rgba32(80, 100, 145, 255),
                         scale=(self.width - 0.06, row_h - 0.012),
                         position=(0, y), z=0.04)
            btn.on_click = Func(self._buy, upg.id)

            left = -self.width / 2 + 0.05
            name = Text(parent=self.body, text=upg.name,
                        position=(left, y + 0.018), scale=1.25,
                        color=color.white, z=0.03)
            desc = Text(parent=self.body, text=upg.description,
                        position=(left, y - 0.012), scale=0.92,
                        color=color.rgb32(155, 162, 180), z=0.03)
            level = Text(parent=self.body, text="", origin=(0, 0),
                         position=(0.20, y), scale=1.05,
                         color=color.rgb32(140, 200, 255), z=0.03)
            price = Text(parent=self.body, text="", origin=(1, 0),
                         position=(self.width / 2 - 0.05, y), scale=1.3,
                         color=color.rgb32(120, 235, 140), z=0.03)

            self.rows.append({"upg": upg, "btn": btn, "level": level,
                              "price": price, "name": name, "desc": desc})

        # Pie: reparar y repostar también desde aquí.
        y = top - len(upgrades) * row_h - 0.03
        self.repair_btn = Button(parent=self.body, model="quad", text="",
                                 color=color.rgba32(80, 36, 36, 255),
                                 highlight_color=color.rgba32(120, 54, 54, 255),
                                 scale=(self.width / 2 - 0.06, 0.062),
                                 position=(-self.width / 4 + 0.015, y), z=0.04)
        self.repair_btn.on_click = Func(self._repair)
        self.repair_text = Text(parent=self.body, text="Reparar", origin=(0, 0),
                                position=(-self.width / 4 + 0.015, y), scale=1.15,
                                color=color.white, z=0.03)

        self.refuel_btn = Button(parent=self.body, model="quad", text="",
                                 color=color.rgba32(36, 66, 46, 255),
                                 highlight_color=color.rgba32(54, 100, 68, 255),
                                 scale=(self.width / 2 - 0.06, 0.062),
                                 position=(self.width / 4 - 0.015, y), z=0.04)
        self.refuel_btn.on_click = Func(self._refuel)
        self.refuel_text = Text(parent=self.body, text="Repostar", origin=(0, 0),
                                position=(self.width / 4 - 0.015, y), scale=1.15,
                                color=color.white, z=0.03)

        self.money_text = Text(parent=self.body, text="", origin=(1, 0),
                               position=(self.width / 2 - 0.03, self.height / 2 - 0.06),
                               scale=1.7, color=color.rgb32(255, 215, 90), z=0.03)

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------
    def _buy(self, upgrade_id: str) -> None:
        self.ctx.state.buy_upgrade(upgrade_id)
        self.refresh()

    def _repair(self) -> None:
        self.ctx.state.repair()
        self.refresh()

    def _refuel(self) -> None:
        # El precio sale del sitio donde estás parado.
        service = getattr(self, "service_point", None)
        price = service.fuel_price if service else 2.2
        self.ctx.state.refuel(price)
        self.refresh()

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        state = self.ctx.state
        self.money_text.text = f"$ {state.money:,}"

        for row in self.rows:
            upg = row["upg"]
            level = state.level_of(upg.id)
            row["level"].text = f"Nv {level}/{upg.max_level}"

            cost = state.upgrade_cost(upg.id)
            if cost is None:
                row["price"].text = "MÁXIMO"
                row["price"].color = color.rgb32(150, 158, 175)
                row["btn"].color = color.rgba32(30, 34, 46, 255)
            else:
                row["price"].text = f"$ {cost:,}"
                puede = state.can_afford(cost)
                row["price"].color = (color.rgb32(120, 235, 140) if puede
                                      else color.rgb32(255, 110, 100))
                row["btn"].color = color.rgba32(38, 44, 66, 255)

        rc = state.repair_cost()
        self.repair_text.text = f"Reparar  ${rc:,}" if rc > 0 else "Camión impecable"

        service = getattr(self, "service_point", None)
        price = service.fuel_price if service else 2.2
        fc = state.refuel_cost(price)
        self.refuel_text.text = f"Repostar  ${fc:,}" if fc > 0 else "Tanque lleno"
