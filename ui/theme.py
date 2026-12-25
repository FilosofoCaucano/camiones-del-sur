"""
Letras, colores y tarjetas
==========================
Todo lo que se ve encima del juego sale de aquí, para que el tablero, los
paneles y el menú parezcan de la misma familia: tarjetas color hueso con el
canto de abajo más oscuro, Rubik en los números y títulos y Atkinson
Hyperlegible en lo demás.
"""
from __future__ import annotations

from pathlib import Path

from panda3d.core import FontPool, TextNode, getModelPath
from ursina import Button, Entity, Quad, Text, application, color

from world import palette as P

FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
application.fonts_folder = FONTS
getModelPath().append_path(str(FONTS))

TITLE = "Rubik-ExtraBold.ttf"
BOLD = "Atkinson-Bold.ttf"
REGULAR = "Atkinson-Regular.ttf"
Text.default_font = REGULAR


def rgb(c, alpha: int = 255):
    return color.rgba32(int(c[0]), int(c[1]), int(c[2]), alpha)


INK = rgb(P.INK)
MUTED = rgb((92, 100, 92))
CARD = rgb((255, 252, 244))
EDGE = rgb((198, 184, 150))
TRACK = rgb((226, 217, 195))
GOLD = rgb(P.GOLD)
DARK_GOLD = rgb((138, 98, 14))
BLUE = rgb(P.BLUE)
NIGHT = rgb(P.NIGHT)
RED = rgb((190, 58, 40))
GREEN = rgb((34, 128, 78))
TEAL = rgb(P.TEAL)
WHITE = color.white


def card(parent, x, y, w, h, tint=CARD, edge=EDGE, radius=0.012, drop=0.007, z=0.0,
         **kwargs) -> Entity:
    """Tarjeta con (x, y) en la esquina de arriba a la izquierda."""
    base = Entity(parent=parent, position=(x + w / 2, y - h / 2, z), **kwargs)
    if drop:
        Entity(parent=base, model=Quad(radius=radius / h, aspect=w / h), color=edge,
               scale=(w, h), position=(0, -drop, 0.02))
    base.face = Entity(parent=base, model=Quad(radius=radius / h, aspect=w / h), color=tint,
                       scale=(w, h), z=0.01)
    return base


def button(parent, x, y, w, h, tint, on_click, edge=None, z=0.0, radius=0.012) -> Button:
    """Botón con canto. (x, y) es la esquina de arriba a la izquierda."""
    forma = dict(radius=radius / h, aspect=w / h)
    centro = (x + w / 2, y - h / 2)
    canto = Entity(parent=parent, model=Quad(**forma), scale=(w, h), z=z + 0.01,
                   position=(centro[0], centro[1] - 0.007, z + 0.01),
                   color=edge or tint.tint(-0.22))
    b = Button(parent=parent, model=Quad(**forma), scale=(w, h),
               position=(*centro, z), color=tint)
    b.highlight_color = tint.tint(0.06)
    b.pressed_color = tint.tint(-0.08)
    b.on_click = on_click
    b.edge = canto
    return b


def text(parent, content, x, y, size=1.0, font=REGULAR, tint=INK, align="left", z=-0.01,
         **kwargs) -> Text:
    """Texto con `y` en el centro de la línea. `align`: left, center o right."""
    origen = {"left": (-0.5, 0), "center": (0, 0), "right": (0.5, 0)}[align]
    return Text(parent=parent, text=content, font=font, origin=origen, position=(x, y, z),
                scale=size, color=tint, **kwargs)


def text_width(content: str, font: str = REGULAR, size: float = 1.0) -> float:
    """Ancho que ocupará un texto, para hacerle la tarjeta a la medida."""
    nodo = TextNode("medida")
    nodo.setFont(FontPool.loadFont(font))
    return max((nodo.calcWidth(linea) for linea in content.split("\n")), default=0) * Text.size * size


def tag(parent, content, accent) -> None:
    """Cartel flotante con el nombre de un pueblo o de una gasolinera."""
    size = 5.2
    w, h = text_width(content, TITLE, size) + 0.14, 0.21
    forma = dict(radius=0.045 / h, aspect=w / h)
    Entity(parent=parent, model=Quad(**forma), scale=(w, h), color=rgb(P.shade(accent, 0.8)),
           position=(0, -0.026, 0.04))
    Entity(parent=parent, model=Quad(**forma), scale=(w, h), color=CARD, position=(0, 0, 0.02))
    Text(parent=parent, text=content, font=TITLE, origin=(0, 0), scale=size,
         position=(0, 0, 0), color=INK)
