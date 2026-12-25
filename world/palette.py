"""
Colores del mundo
=================
Todos en 0-255, como los ve cualquier selector de color. `MeshBuilder` los
pasa a 0-1 al construir la malla, así que aquí no hay que acordarse de la
trampa de `color.rgb()` en ursina 8.
"""
from __future__ import annotations

# Cielo y aire
SKY_TOP = (38, 104, 214)
SKY_MID = (112, 172, 236)
HORIZON = (226, 232, 226)
CLOUD = (255, 253, 246)

# Campo
GRASS = [(104, 154, 72), (116, 164, 76), (94, 144, 68), (128, 170, 82)]
DIRT = (186, 150, 100)
SAND = (232, 212, 162)
SEA = (38, 132, 176)
ROCK = (150, 146, 136)

# Carretera
ASPHALT = (70, 72, 80)
LINE_WHITE = (240, 238, 228)
LINE_YELLOW = (240, 190, 56)

# Pueblo
WALL = [(250, 244, 230), (246, 236, 214), (252, 248, 240)]
TILE = [(196, 84, 46), (182, 74, 42), (208, 98, 56)]
STONE = [(208, 194, 162), (200, 186, 154), (214, 202, 172)]
WOOD = (110, 72, 44)
GLASS = (52, 82, 112)
GLASS_LIGHT = (150, 194, 220)
BRICK = [(188, 104, 72), (174, 94, 66), (200, 120, 84)]

# Montañas, de la más cercana a la más lejana
HILLS = [(92, 140, 70), (78, 126, 78), (70, 116, 100)]
MOUNTAIN = (72, 112, 138)
SNOW = (246, 248, 250)

# Marca, la misma en el camión, los carteles y los paneles
BLUE = (23, 71, 214)
NIGHT = (11, 29, 92)
BONE = (244, 239, 226)
GOLD = (226, 178, 59)
RED_TILE = (201, 86, 47)
TEAL = (47, 163, 154)
INK = (20, 35, 28)
CHROME = (204, 210, 216)
STEEL = (128, 134, 144)
RUBBER = (38, 38, 44)


def mix(a, b, t: float):
    """Mezcla dos colores. t=0 da `a` y t=1 da `b`."""
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def shade(c, k: float):
    """Aclara (k > 1) u oscurece (k < 1)."""
    return tuple(max(0.0, min(255.0, v * k)) for v in c)
