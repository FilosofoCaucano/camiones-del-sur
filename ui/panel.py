"""
Panel base
==========
Base común del taller, el tablón de encargos y la pausa.

Un panel es un `Entity` padre: mostrarlo u ocultarlo es una línea, y al
abrirse o cerrarse avisa a quien corresponda con `ctx.ui_blocking`.
"""
from __future__ import annotations

from ursina import Entity, camera

from core.idiomas import t
from ui import theme


class Panel:
    """Panel modal. Mientras está abierto, `ctx.ui_blocking` impide conducir."""

    title = "Panel"
    hint = "Esc o la misma tecla para cerrar"
    width = 0.90
    height = 0.72
    pad = 0.045

    def __init__(self, ctx):
        self.ctx = ctx
        self.root = Entity(parent=camera.ui, name=f"panel_{self.title}", enabled=False, z=-0.5)

        # Velo para atenuar el juego de fondo.
        Entity(parent=self.root, model="quad", color=theme.rgb((11, 29, 92), 130),
               scale=(4, 2), z=0.1)

        # Todo el contenido usa la esquina de arriba a la izquierda como origen.
        self.body = Entity(parent=self.root, position=(-self.width / 2, self.height / 2, 0))
        theme.card(self.body, 0, 0, self.width, self.height, radius=0.018, drop=0.010, z=0.05)
        self.title_text = theme.text(self.body, t(self.title), self.pad, -0.062, 1.9, theme.TITLE)
        self.hint_text = theme.text(self.body, t(self.hint), self.pad, -0.108, 0.98,
                                    tint=theme.MUTED)
        self.build()

    # ------------------------------------------------------------------
    def build(self) -> None:
        """Las subclases construyen su contenido aquí."""

    def refresh(self) -> None:
        """Se llama cada frame mientras el panel está abierto."""

    def on_open(self) -> None:
        pass

    def on_close(self) -> None:
        pass

    @staticmethod
    def put(label, content: str) -> None:
        """Rehacer un texto cuesta; solo se hace si cambió."""
        if label.text != content:
            label.text = content

    # ------------------------------------------------------------------
    @property
    def is_open(self) -> bool:
        return self.root.enabled

    def open(self) -> None:
        if self.is_open:
            return
        self.root.enabled = True
        self.ctx.ui_blocking = True
        self.on_open()
        self.refresh()

    def close(self) -> None:
        if not self.is_open:
            return
        self.root.enabled = False
        self.ctx.ui_blocking = False
        self.on_close()

    def toggle(self) -> None:
        self.close() if self.is_open else self.open()

    def destroy(self) -> None:
        from ursina import destroy
        destroy(self.root)
