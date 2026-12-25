"""
Pausa
=====
Es un panel superpuesto, **no** una escena aparte.

Si la pausa fuese una escena, cambiar a ella ejecutaría `on_exit` de la
escena de conducción y destruiría la partida solo por pulsar Esc. Al ser un
panel, el mundo sigue intacto detrás y solo se congela el tiempo.
"""
from __future__ import annotations

from ursina import Func

from core.idiomas import decimal, t
from core.mathutils import money
from ui import theme
from ui.panel import Panel


class PausePanel(Panel):
    title = "Pausa"
    hint = "Esc para seguir conduciendo"
    width = 0.56
    height = 0.60

    def __init__(self, ctx, on_resume, on_save, on_menu, on_quit):
        self._on_resume = on_resume
        self._on_save = on_save
        self._on_menu = on_menu
        self._on_quit = on_quit
        super().__init__(ctx)

    def build(self) -> None:
        m, w = self.pad, self.width - 2 * self.pad
        hueso = theme.rgb((244, 239, 226))
        for i, (label, fn, tint, tinta) in enumerate((
                ("Seguir conduciendo", self._resume, theme.GOLD, theme.INK),
                ("Guardar partida", self._save, hueso, theme.INK),
                ("Volver al menú", self._menu, hueso, theme.INK),
                ("Salir del juego", self._quit, hueso, theme.RED))):
            y = -0.150 - i * 0.080
            theme.button(self.body, m, y, w, 0.062, tint, Func(fn),
                         edge=theme.DARK_GOLD if tint is theme.GOLD else theme.EDGE)
            theme.text(self.body, t(label), self.width / 2, y - 0.031, 1.2, theme.BOLD, tinta,
                       align="center")

        self.stats = [theme.text(self.body, "", m, -0.500, 1.0, tint=theme.MUTED),
                      theme.text(self.body, "", m, -0.532, 1.0, tint=theme.MUTED)]

    # ------------------------------------------------------------------
    def _resume(self) -> None:
        self.close()
        self._on_resume()

    def _save(self) -> None:
        self._on_save()

    def _menu(self) -> None:
        self.close()
        self._on_menu()

    def _quit(self) -> None:
        self._on_quit()

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        s = self.ctx.state.stats
        self.put(self.stats[0], t("Entregas: {n}     Fallidas: {f}", n=s["delivered"], f=s["failed"]))
        self.put(self.stats[1], t("Recorrido: {km} km     Ganado: {precio}",
                                km=decimal(s["distance"] / 1000), precio=money(s["earned"])))
