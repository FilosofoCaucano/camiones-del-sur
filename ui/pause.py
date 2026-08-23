"""
Pausa
=====
Es un panel superpuesto, **no** una escena aparte.

Si la pausa fuese una escena, cambiar a ella ejecutaría `on_exit` de la
escena de conducción y destruiría el mundo entero solo por pulsar ESC. Al
ser un panel, el mundo sigue intacto detrás y solo se congela el tiempo.
"""
from __future__ import annotations

from ursina import Button, Func, Text, color

from ui.panel import Panel


class PausePanel(Panel):
    title = "PAUSA"
    width = 0.52
    height = 0.52

    def __init__(self, ctx, on_resume, on_save, on_menu, on_quit):
        self._on_resume = on_resume
        self._on_save = on_save
        self._on_menu = on_menu
        self._on_quit = on_quit
        super().__init__(ctx)

    def build(self) -> None:
        self.hint_text.text = "ESC para seguir conduciendo"

        opciones = [
            ("Continuar", self._resume, color.rgba32(38, 60, 46, 255)),
            ("Guardar partida", self._save, color.rgba32(36, 46, 70, 255)),
            ("Volver al menú", self._menu, color.rgba32(60, 50, 34, 255)),
            ("Salir del juego", self._quit, color.rgba32(70, 36, 36, 255)),
        ]

        top = self.height / 2 - 0.17
        for i, (label, fn, col) in enumerate(opciones):
            y = top - i * 0.082
            btn = Button(parent=self.body, model="quad", text="",
                         color=col,
                         highlight_color=color.rgba32(
                             min(255, col[0] * 255 + 30),
                             min(255, col[1] * 255 + 30),
                             min(255, col[2] * 255 + 30), 255),
                         scale=(self.width - 0.08, 0.062),
                         position=(0, y), z=0.04)
            btn.on_click = Func(fn)
            Text(parent=self.body, text=label, origin=(0, 0),
                 position=(0, y), scale=1.2, color=color.white, z=0.03)

        self.stats_text = Text(parent=self.body, text="", origin=(0, 0),
                               position=(0, -self.height / 2 + 0.09), scale=0.95,
                               color=color.rgb32(160, 168, 185), z=0.03)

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
        self.stats_text.text = (
            f"Entregas: {s['delivered']}   ·   Fallidas: {s['failed']}   ·   "
            f"Recorrido: {s['distance'] / 1000:.1f} km   ·   "
            f"Ganado: ${s['earned']:,}"
        )
