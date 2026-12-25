"""
Taller de mejoras
=================
Construye la lista de mejoras **desde el contenido**, no a mano: se añade una
entrada en `content/data/upgrades.json` y aparece sola, con su nivel, su
precio y su tope.
"""
from __future__ import annotations

from ursina import Entity, Func

from core.idiomas import t
from core.mathutils import money
from ui import theme
from ui.panel import Panel

ROW = theme.rgb((244, 239, 226))


class ShopPanel(Panel):
    title = "Taller"
    hint = "Haz clic en una mejora para comprarla. T o Esc para cerrar."
    width = 1.04

    def __init__(self, ctx):
        self.row_h = 0.088
        self.height = 0.15 + len(ctx.content.upgrade_list()) * self.row_h + 0.115
        self.service_point = None
        super().__init__(ctx)

    def build(self) -> None:
        self.rows = []
        m, w = self.pad, self.width - 2 * self.pad
        y = -0.150

        for upg in self.ctx.content.upgrade_list():
            btn = theme.button(self.body, m, y, w, self.row_h - 0.018, ROW,
                               Func(self._buy, upg.id), edge=theme.EDGE)
            medio = y - (self.row_h - 0.018) / 2
            theme.text(self.body, t(upg.name), m + 0.022, medio + 0.015, 1.15, theme.BOLD)
            theme.text(self.body, t(upg.description), m + 0.022, medio - 0.015, 0.95,
                       tint=theme.MUTED)
            # Un punto por nivel: se ve de un vistazo cuánto falta.
            puntos = []
            for i in range(upg.max_level):
                puntos.append(Entity(parent=self.body, model="circle", scale=0.0165,
                                     position=(m + 0.615 + i * 0.023, medio, -0.02),
                                     color=theme.TRACK))
            price = theme.text(self.body, "", m + w - 0.022, medio, 1.35, theme.TITLE,
                               align="right")
            self.rows.append({"upg": upg, "btn": btn, "dots": puntos, "price": price})
            y -= self.row_h

        # Pie: reparar y repostar también desde aquí.
        y -= 0.012
        mitad = (w - 0.025) / 2
        self.repair_btn = theme.button(self.body, m, y, mitad, 0.062, theme.BLUE,
                                       Func(self._repair))
        self.repair_text = theme.text(self.body, "", m + mitad / 2, y - 0.031, 1.15, theme.BOLD,
                                      theme.WHITE, align="center")
        x = m + mitad + 0.025
        self.refuel_btn = theme.button(self.body, x, y, mitad, 0.062, theme.GREEN,
                                       Func(self._refuel))
        self.refuel_text = theme.text(self.body, "", x + mitad / 2, y - 0.031, 1.15, theme.BOLD,
                                      theme.WHITE, align="center")

        self.money_text = theme.text(self.body, "", self.width - self.pad, -0.062, 1.9,
                                     theme.TITLE, theme.GREEN, align="right")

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
        self.ctx.state.refuel(self._fuel_price())
        self.refresh()

    def _fuel_price(self) -> float:
        # El precio sale del sitio donde estás parado.
        return self.service_point.fuel_price if self.service_point else 2.2

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        state = self.ctx.state
        self.put(self.money_text, money(state.money))

        for row in self.rows:
            upg = row["upg"]
            nivel = state.level_of(upg.id)
            for i, punto in enumerate(row["dots"]):
                punto.color = theme.GOLD if i < nivel else theme.TRACK

            cost = state.upgrade_cost(upg.id)
            if cost is None:
                self.put(row["price"], t("Al máximo"))
                row["price"].color = theme.MUTED
            else:
                self.put(row["price"], money(cost))
                row["price"].color = theme.GREEN if state.can_afford(cost) else theme.RED

        rc = state.repair_cost()
        self.put(self.repair_text, t("Reparar {precio}", precio=money(rc)) if rc > 0
                 else t("El camión está impecable"))
        fc = state.refuel_cost(self._fuel_price())
        self.put(self.refuel_text, t("Repostar {precio}", precio=money(fc)) if fc > 0
                 else t("El tanque está lleno"))
