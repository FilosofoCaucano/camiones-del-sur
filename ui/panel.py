"""
Panel base
==========
Base común de la tienda y el tablón de encargos.

En el original, `ShopUI` guardaba sus widgets en una lista y los apagaba uno
a uno (`_set_visible`), y el modo de juego se llevaba con un string suelto
(`state.mode = "shop"`) que había que acordarse de sincronizar a mano en dos
sitios. Aquí un panel es un `Entity` padre: mostrarlo u ocultarlo es una
línea, y al cerrarse avisa a quien corresponda.
"""
from __future__ import annotations

from ursina import Entity, Text, camera, color


class Panel:
    """Panel modal. Mientras está abierto, `ctx.ui_blocking` impide conducir."""

    title = "Panel"
    width = 0.90
    height = 0.72

    def __init__(self, ctx):
        self.ctx = ctx
        self.root = Entity(parent=camera.ui, name=f"panel_{self.title}",
                           enabled=False)

        # Velo para atenuar el juego de fondo.
        Entity(parent=self.root, model="quad",
               color=color.rgba32(0, 0, 0, 130),
               scale=(2.2, 1.2), z=0.1)

        Entity(parent=self.root, model="quad",
               color=color.rgba32(16, 19, 30, 245),
               scale=(self.width, self.height), z=0.05)
        Entity(parent=self.root, model="quad",
               color=color.rgba32(90, 110, 150, 200),
               scale=(self.width + 0.006, self.height + 0.006), z=0.06)

        self.title_text = Text(parent=self.root, text=self.title,
                               position=(-self.width / 2 + 0.03, self.height / 2 - 0.05),
                               scale=1.9, color=color.rgb32(255, 215, 90))
        self.hint_text = Text(parent=self.root, text="ESC o la misma tecla para cerrar",
                              position=(-self.width / 2 + 0.03, self.height / 2 - 0.095),
                              scale=0.95, color=color.rgb32(150, 158, 175))

        self.body = Entity(parent=self.root)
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
