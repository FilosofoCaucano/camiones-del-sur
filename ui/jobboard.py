"""
Tablón de encargos
==================
Deja **elegir** el trabajo, en vez de que el juego imponga uno.

En el original no había elección posible: `create_job()` generaba un encargo
al azar, te teletransportaba a la ciudad de salida y ese era tu trabajo.
Aquí se ven varias ofertas con su carga, su destino, su distancia y su pago,
y se acepta la que interese.
"""
from __future__ import annotations

from ursina import Button, Func, Text, color

from ui.panel import Panel


class JobBoardPanel(Panel):
    title = "ENCARGOS DISPONIBLES"
    width = 1.05
    height = 0.66

    def __init__(self, ctx, job_system):
        self.job_system = job_system
        super().__init__(ctx)

    def build(self) -> None:
        self.rows = []
        top = self.height / 2 - 0.18
        row_h = 0.115

        for i in range(3):
            y = top - i * row_h
            btn = Button(parent=self.body, model="quad",
                         color=color.rgba32(34, 42, 62, 255),
                         highlight_color=color.rgba32(56, 72, 108, 255),
                         scale=(self.width - 0.06, row_h - 0.014),
                         position=(0, y), z=0.04)
            btn.on_click = Func(self._accept, i)

            left = -self.width / 2 + 0.05
            cargo = Text(parent=self.body, text="", position=(left, y + 0.028),
                         scale=1.3, color=color.white, z=0.03)
            route = Text(parent=self.body, text="", position=(left, y - 0.002),
                         scale=1.0, color=color.rgb32(140, 200, 255), z=0.03)
            detail = Text(parent=self.body, text="", position=(left, y - 0.032),
                          scale=0.92, color=color.rgb32(155, 162, 180), z=0.03)
            pay = Text(parent=self.body, text="", origin=(1, 0),
                       position=(self.width / 2 - 0.05, y), scale=1.5,
                       color=color.rgb32(120, 235, 140), z=0.03)

            self.rows.append({"btn": btn, "cargo": cargo, "route": route,
                              "detail": detail, "pay": pay})

        self.empty_text = Text(parent=self.body, text="", origin=(0, 0),
                               position=(0, 0), scale=1.2,
                               color=color.rgb32(180, 186, 200), z=0.03)

        self.capacity_text = Text(parent=self.body, text="", origin=(1, 0),
                                  position=(self.width / 2 - 0.03,
                                            self.height / 2 - 0.06),
                                  scale=1.15, color=color.rgb32(255, 215, 90), z=0.03)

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
        self.capacity_text.text = f"Capacidad: {ctx.state.capacity:.0f} t"

        if ctx.state.current_job is not None:
            for row in self.rows:
                self._hide(row)
            self.empty_text.text = ("Ya tienes un encargo en curso.\n"
                                    "Entrégalo o abandónalo (K) para aceptar otro.")
            return

        offers = self.job_system.offers
        if not offers:
            for row in self.rows:
                self._hide(row)
            self.empty_text.text = "No hay encargos aquí ahora mismo."
            return

        self.empty_text.text = ""
        for i, row in enumerate(self.rows):
            if i >= len(offers):
                self._hide(row)
                continue

            job = offers[i]
            start = ctx.content.city(job.start_city)
            end = ctx.content.city(job.end_city)

            row["btn"].enabled = True
            row["cargo"].enabled = True
            row["route"].enabled = True
            row["detail"].enabled = True
            row["pay"].enabled = True

            row["cargo"].text = f"{job.cargo_name}  ·  {job.weight:.0f} t"
            row["route"].text = f"{start.name}  ->  {end.name}"
            row["detail"].text = (f"{job.distance:.0f} m  ·  "
                                  f"{job.time_limit:.0f}s de plazo")
            row["pay"].text = f"$ {job.reward:,}"

    def _hide(self, row) -> None:
        for key in ("btn", "cargo", "route", "detail", "pay"):
            row[key].enabled = False
