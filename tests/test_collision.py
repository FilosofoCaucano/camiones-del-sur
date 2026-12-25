"""
Tests de colisiones.

Se puede estrellar un camión contra un edificio sin abrir una ventana,
porque domain/collision.py no importa ursina.

    python tests/test_collision.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import GameConfig
from content.loader import load_content
from core.mathutils import dist2d
from domain.collision import (BoxObstacle, CircleObstacle, CollisionWorld,
                              build_collision_world, truck_samples)
from domain.layout import build_layout
from domain.truck_physics import Controls, TruckModifiers, TruckPhysics

CONTENT = load_content()
CONFIG = GameConfig()
LAYOUT = build_layout(CONTENT, CONFIG)


def nuevo_camion(x=0.0, z=0.0, heading=0.0, speed=0.0) -> TruckPhysics:
    p = TruckPhysics(CONFIG.truck, bounds=CONFIG.world.bounds)
    p.place_at(x, z, heading)
    p.speed = speed
    return p


# ---------------------------------------------------------------------------
# Geometría
# ---------------------------------------------------------------------------
def test_caja_detecta_solape():
    w = CollisionWorld()
    caja = BoxObstacle(0, 0, 5, 5)
    # Centro justo al lado del borde derecho, radio 2 -> solapa 1
    pen = w.penetration(6.0, 0.0, 2.0, caja)
    assert pen is not None
    depth, nx, nz = pen
    assert abs(depth - 1.0) < 1e-6
    assert nx > 0.9 and abs(nz) < 1e-6


def test_caja_sin_solape_devuelve_none():
    w = CollisionWorld()
    caja = BoxObstacle(0, 0, 5, 5)
    assert w.penetration(20.0, 0.0, 2.0, caja) is None


def test_centro_dentro_de_la_caja_sale_por_la_cara_mas_cercana():
    """Si el camión aparece dentro de un muro, tiene que poder salir."""
    w = CollisionWorld()
    caja = BoxObstacle(0, 0, 10, 10)
    pen = w.penetration(8.0, 0.0, 1.0, caja)   # dentro, pegado a la cara +X
    assert pen is not None
    depth, nx, nz = pen
    assert nx > 0.9, "debería empujar hacia +X"
    assert depth > 0


def test_circulo_detecta_solape():
    w = CollisionWorld()
    arbol = CircleObstacle(10, 0, 1.0)
    pen = w.penetration(10.5, 0.0, 1.0, arbol)
    assert pen is not None
    assert pen[0] > 0


# ---------------------------------------------------------------------------
# Rejilla espacial
# ---------------------------------------------------------------------------
def test_la_rejilla_encuentra_lo_cercano_y_descarta_lo_lejano():
    w = CollisionWorld()
    w.add(BoxObstacle(0, 0, 4, 4))
    w.add(BoxObstacle(500, 500, 4, 4))

    cerca = w.nearby(0, 0, 5)
    assert len(cerca) == 1
    assert w.nearby(500, 500, 5)[0].x == 500


def test_obstaculo_grande_entra_en_varias_celdas():
    """Un edificio mayor que una celda debe encontrarse desde cualquiera."""
    w = CollisionWorld(cell_size=10.0)
    w.add(BoxObstacle(0, 0, 25, 25))       # ocupa muchas celdas
    assert w.nearby(20, 20, 1), "no se encontró desde una esquina"
    assert w.nearby(-20, -20, 1), "no se encontró desde la esquina opuesta"


def test_no_devuelve_duplicados():
    w = CollisionWorld(cell_size=10.0)
    w.add(BoxObstacle(0, 0, 25, 25))
    cerca = w.nearby(0, 0, 30)
    assert len(cerca) == len(set(id(o) for o in cerca))


# ---------------------------------------------------------------------------
# Resolución contra el camión
# ---------------------------------------------------------------------------
def test_el_camion_no_atraviesa_un_edificio():
    """Regresión: el juego original no tenía ni un collider."""
    w = CollisionWorld()
    w.add(BoxObstacle(0, 30, 5, 5, "building"))

    truck = nuevo_camion(x=0, z=0, heading=0.0)   # mirando a +Z, hacia el muro
    mods = TruckModifiers()

    for _ in range(600):
        truck.step(1 / 60, Controls(throttle=1.0), mods)
        w.resolve(truck, truck_samples())

    # El muro va de z=25 a z=35. El morro está a +3.6 con radio 1.3, así que
    # el centro del camión no puede pasar de ~20.
    assert truck.z < 22.0, f"atravesó el edificio, z={truck.z:.1f}"


def test_chocar_de_frente_para_el_camion():
    w = CollisionWorld()
    w.add(BoxObstacle(0, 20, 6, 6, "building"))

    truck = nuevo_camion(x=0, z=0, heading=0.0, speed=30.0)
    impacto = None
    for _ in range(120):
        truck.step(1 / 60, Controls(throttle=1.0), TruckModifiers())
        r = w.resolve(truck, truck_samples())
        if r.hit:
            impacto = r
            break

    assert impacto is not None, "nunca detectó el choque"
    assert impacto.severity > 0.3, f"un impacto frontal a 30 u/s debería doler ({impacto.severity})"
    assert abs(truck.speed) < impacto.speed_before, "el choque no frenó el camión"


def test_rozar_de_lado_apenas_frena():
    """Un roce en paralelo no puede parar el camión como un impacto frontal."""
    w = CollisionWorld()
    # Muro largo paralelo al avance, pegado al costado.
    w.add(BoxObstacle(2.6, 20, 0.5, 30, "building"))

    truck = nuevo_camion(x=0, z=0, heading=0.0, speed=25.0)
    for _ in range(30):
        truck.step(1 / 60, Controls(throttle=1.0), TruckModifiers())
        w.resolve(truck, truck_samples())

    assert truck.speed > 12.0, f"un roce lateral frenó de más ({truck.speed:.1f})"


def test_el_remolque_tambien_colisiona():
    """Con un solo círculo, medio remolque se metería dentro del edificio."""
    w = CollisionWorld()
    # Obstáculo detrás del centro del camión, a la altura del remolque.
    w.add(BoxObstacle(0, -6, 3, 3, "building"))

    truck = nuevo_camion(x=0, z=0, heading=0.0)
    res = w.resolve(truck, truck_samples())
    assert res.hit, "el remolque debería estar tocando el obstáculo"


def test_un_arbol_hace_menos_dano_que_un_edificio():
    from systems.collision import DAMAGE_FACTOR
    assert DAMAGE_FACTOR["tree"] < DAMAGE_FACTOR["building"]


def test_el_empuje_esta_acotado():
    """Aparecer muy dentro de un muro no puede catapultar el camión."""
    w = CollisionWorld()
    w.add(BoxObstacle(0, 0, 40, 40, "building"))

    truck = nuevo_camion(x=0, z=0)
    res = w.resolve(truck, truck_samples())
    desplazamiento = (res.push_x ** 2 + res.push_z ** 2) ** 0.5
    assert desplazamiento <= 2.51, f"empuje desbocado: {desplazamiento}"


# ---------------------------------------------------------------------------
# Integración con el mundo real
# ---------------------------------------------------------------------------
def test_el_mundo_genera_obstaculos():
    w = build_collision_world(LAYOUT, CONTENT, CONFIG)
    esperados = len(LAYOUT.buildings) + len(LAYOUT.trees) + len(LAYOUT.props)
    assert w.count == esperados
    assert w.count > 100, "el mundo debería tener bastantes obstáculos"


def test_el_trazado_es_determinista():
    """
    Regresión del bug que este diseño evita: si dibujo y colisiones calculan
    las posiciones por separado, aparecen muros invisibles.
    """
    a = build_layout(CONTENT, CONFIG)
    b = build_layout(CONTENT, CONFIG)
    assert [t.x for t in a.trees] == [t.x for t in b.trees]
    assert [x.height for x in a.buildings] == [x.height for x in b.buildings]


def test_las_carreteras_estan_despejadas():
    """Conducir por el asfalto no puede chocar con nada."""
    from domain.roads import RoadNetwork
    w = build_collision_world(LAYOUT, CONTENT, CONFIG)
    roads = RoadNetwork(CONTENT, CONFIG.truck.road_half_width)

    bloqueos = []
    for seg in roads.segments:
        pasos = 60
        for i in range(1, pasos):
            t = i / pasos
            x = seg.ax + (seg.bx - seg.ax) * t
            z = seg.az + (seg.bz - seg.az) * t
            # Saltar los tramos que entran en una ciudad: ahí sí hay edificios
            # cerca, y el camión llega por la plaza.
            if roads.in_city_zone(x, z):
                continue
            for obs in w.nearby(x, z, 3.0):
                if w.penetration(x, z, 2.2, obs) is not None:
                    bloqueos.append((seg.a_id, seg.b_id, round(x), round(z),
                                     obs.kind))
    assert not bloqueos, f"obstáculos en mitad de la carretera: {bloqueos[:6]}"


def test_las_zonas_de_entrega_estan_despejadas():
    """
    Si un edificio cae sobre la plaza central, el encargo es imposible: hay
    que poder llegar al centro de la ciudad y pararse allí para cargar.

    Este test cazó justo eso al añadir colisiones: la planta original ponía
    edificios a ±7 y ±13 del centro, encima mismo de la zona de carga.
    """
    from domain.layout import PLAZA_RADIUS
    w = build_collision_world(LAYOUT, CONTENT, CONFIG)

    problemas = []
    for city in CONTENT.city_list():
        radio = PLAZA_RADIUS * city.size
        for obs in w.nearby(city.x, city.z, radio + 8):
            if w.penetration(city.x, city.z, radio, obs) is not None:
                problemas.append((city.name, obs.kind,
                                  round(dist2d(city.x, city.z, obs.x, obs.z))))
    assert not problemas, f"la plaza está bloqueada: {problemas[:6]}"


def test_se_puede_llegar_conduciendo_al_centro_de_cada_ciudad():
    """Comprobación de extremo a extremo: entrar por la carretera y parar."""
    from domain.roads import RoadNetwork
    w = build_collision_world(LAYOUT, CONTENT, CONFIG)
    roads = RoadNetwork(CONTENT, CONFIG.truck.road_half_width)

    fallos = []
    for city in CONTENT.city_list():
        # Buscar una ruta que llegue a esta ciudad y entrar por ella.
        seg = next((s for s in roads.segments
                    if s.a_id == city.id or s.b_id == city.id), None)
        if seg is None:
            continue

        # Punto de partida: 90 m antes de la ciudad, sobre el eje de la vía.
        if seg.a_id == city.id:
            ox, oz, dx, dz = seg.ax, seg.az, seg.bx - seg.ax, seg.bz - seg.az
        else:
            ox, oz, dx, dz = seg.bx, seg.bz, seg.ax - seg.bx, seg.az - seg.bz
        largo = (dx * dx + dz * dz) ** 0.5
        dx, dz = dx / largo, dz / largo

        truck = nuevo_camion(x=ox + dx * 90, z=oz + dz * 90)
        truck.face_towards(city.x, city.z)

        for _ in range(900):
            d = dist2d(truck.x, truck.z, city.x, city.z)
            if d < 12.0:
                break
            truck.face_towards(city.x, city.z)
            gas = Controls(throttle=1.0) if d > 40 else Controls(throttle=0.35)
            truck.step(1 / 60, gas, TruckModifiers())
            w.resolve(truck, truck_samples())
        else:
            fallos.append((city.name,
                           round(dist2d(truck.x, truck.z, city.x, city.z))))

    assert not fallos, f"no se pudo llegar al centro de: {fallos}"


def test_las_gasolineras_estan_al_borde_de_la_via():
    """Dos tenían los surtidores en plena carretera y otra quedaba a 200 m de todas."""
    from domain.roads import RoadNetwork
    ancho = CONFIG.truck.road_half_width
    vias = RoadNetwork(CONTENT, ancho)

    for st in CONTENT.stations.values():
        assert vias.distance_to_road(st.x, st.z) < 26.0, f"{st.name} queda lejos de la vía"
        for p in (p for p in LAYOUT.props if p.station_id == st.id):
            for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                d = vias.distance_to_road(p.x + sx * p.width / 2, p.z + sz * p.depth / 2)
                assert d > ancho + 1.5, f"{p.kind} de {st.name} a {d:.1f} m del eje"


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    fallos = 0
    pruebas = [(n, f) for n, f in sorted(globals().items())
               if n.startswith("test_") and callable(f)]
    for nombre, fn in pruebas:
        try:
            fn()
            print(f"  ok   {nombre}")
        except Exception as e:
            fallos += 1
            print(f"  FALLA {nombre}: {type(e).__name__}: {e}")
    print(f"\n{len(pruebas) - fallos}/{len(pruebas)} tests pasan")
    sys.exit(1 if fallos else 0)
