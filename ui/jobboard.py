"""
Tablón de encargos
==================
Deja **elegir** el trabajo, en vez de que el juego imponga uno: se ven varias
ofertas con su carga, su destino, su distancia y su pago, y se acepta la que
interese.
"""
from __future__ import annotations

from ursina import Entity, Func, color

from core.idiomas import t
from core.mathutils import money
from ui import theme
from ui.panel import Panel

ROW = theme.rgb((244, 239, 226))
OFFERS = 3


class JobBoardPanel(Panel):
    title = "Encargos"
    hint = "Haz clic en uno para aceptarlo. J o Esc para cerrar."
    width = 1.04
    height = 0.60

    def __init__(self, ctx, job_system):
        self.job_system = job_system
        super().__init__(ctx)

    def build(self) -> None:
        self.rows = []
        m, w, alto = self.pad, self.width - 2 * self.pad, 0.118

        for i in range(OFFERS):
            fila = Entity(parent=self.body, position=(m, -0.150 - i * 0.140, 0))
            theme.button(fila, 0, 0, w, alto, ROW, Func(self._accept, i), edge=theme.EDGE)
            muestra = theme.card(fila, 0.020, -0.022, 0.074, 0.074, drop=0.004, radius=0.010,
                                 z=-0.02)
            self.rows.append({
                "root": fila,
                "swatch": muestra,
                "weight": theme.text(fila, "", 0.057, -0.059, 1.15, theme.TITLE, theme.WHITE,
                                     align="center", z=-0.04),
                "cargo": theme.text(fila, "", 0.116, -0.035, 1.25, theme.BOLD),
                "route": theme.text(fila, "", 0.116, -0.064, 1.02, tint=theme.BLUE),
                "detail": theme.text(fila, "", 0.116, -0.091, 0.95, tint=theme.MUTED),
                "pay": theme.text(fila, "", w - 0.024, -0.059, 1.7, theme.TITLE, theme.GREEN,
                                  align="right"),
            })

        self.empty_text = theme.text(self.body, "", self.width / 2, -self.height / 2 - 0.04, 1.2,
                                     tint=theme.MUTED, align="center")
        self.capacity_text = theme.text(self.body, "", self.width - self.pad, -0.062, 1.15,
                                        theme.BOLD, theme.DARK_GOLD, align="right")

    # ------------------------------------------------------------------
    def _accept(self, index: int) -> None:
        if self.job_system.accept(self.ctx, index):
            self.close()

    def on_open(self) -> None:
        # Si no hay ofertas preparadas (o cambió la capacidad), se regeneran.
        if not self.job_system.offers and self.ctx.state.current_job is None:
            self.job_system.generate_offers(self.ctx)

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        ctx = self.ctx
        self.put(self.capacity_text, t("Tu camión carga hasta {n} toneladas",
                                        n=f"{ctx.state.capacity:.0f}"))

        ofertas = [] if ctx.state.current_job is not None else self.job_system.offers
        if ctx.state.current_job is not None:
            self.put(self.empty_text, t("Ya tienes un encargo en curso.\n"
                                        "Entrégalo, o abandónalo con K, para aceptar otro."))
        elif not ofertas:
            self.put(self.empty_text, t("Aquí no hay encargos ahora mismo."))
        else:
            self.put(self.empty_text, "")

        for i, row in enumerate(self.rows):
            row["root"].enabled = i < len(ofertas)
            if i >= len(ofertas):
                continue
            job = ofertas[i]
            start = ctx.content.city(job.start_city)
            end = ctx.content.city(job.end_city)
            cargo = next((c for c in ctx.content.cargo_list() if c.id == job.cargo_id), None)
            if cargo is not None:
                row["swatch"].face.color = color.rgb(*(c * 0.72 for c in cargo.color))
            self.put(row["weight"], f"{job.weight:.0f} t")
            self.put(row["cargo"], t(job.cargo_name))
            self.put(row["route"], t("De {origen} a {destino}", origen=start.name,
                                     destino=end.name))
            self.put(row["detail"], t("{metros} metros en {segundos} segundos",
                                      metros=f"{job.distance:.0f}",
                                      segundos=f"{job.time_limit:.0f}"))
            self.put(row["pay"], money(job.reward))
