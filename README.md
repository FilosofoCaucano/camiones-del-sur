# Camiones Del Sur 3D

[![tests](https://github.com/FilosofoCaucano/camiones-del-sur/actions/workflows/tests.yml/badge.svg)](https://github.com/FilosofoCaucano/camiones-del-sur/actions/workflows/tests.yml)

> **English:** A 3D truck-driving simulator built with Python and Ursina: take a job, load the cargo, deliver it on time and upgrade the truck. The game rules live in a pure `domain/` layer that is tested without opening a window. The game and documentation are in Spanish.

![El camión entre Bogotá y Barranquilla, con el encargo, la gasolina y el minimapa](docs/captura.jpg)

> **English:** A 3D truck-driving game built with Python and ursina. Take a job, drive to pick up the cargo, deliver it on time and spend the earnings on truck upgrades. The game rules are separate from the graphics, so they can be tested without opening a window. The game and its documentation are in Spanish.

Simulador de transporte por carretera hecho con [ursina](https://www.ursinaengine.org/) (Python + Panda3D).

Coges un encargo, conduces hasta la ciudad donde está la mercancía, la cargas, la llevas a su destino y cobras. Con lo que ganas mejoras el camión.

---

## Cómo jugar

```bash
pip install -r requirements.txt
python main.py
```

### Controles

| Tecla | Acción |
|---|---|
| `W` / `↑` | Acelerar |
| `S` / `↓` | Frenar y marcha atrás |
| `A` / `D` | Girar |
| `SHIFT` | Freno de mano |
| `C` | Cambiar de cámara (persecución / lejana / cabina) |
| `F` | Repostar (parado en una gasolinera) |
| `R` | Reparar (parado en un taller) |
| `T` | Abrir el taller de mejoras |
| `J` | Ver los encargos disponibles |
| `K` | Abandonar el encargo actual (con multa) |
| `F5` | Guardar |
| `ESC` | Pausa |

### El ciclo de juego

1. Párate en una ciudad y pulsa `J` para ver los encargos.
2. Acepta uno. **Conduce** hasta la ciudad de origen: no hay teletransporte.
3. Párate en la zona verde para cargar. Ahí arranca el cronómetro.
4. Lleva la carga a destino y párate en la zona verde para entregar.
5. Cobras. Llegar pronto suma, llegar tarde resta, y llegar con el camión destrozado resta más.

Cuidado con la gasolina: el consumo sube con la velocidad, con el peso y si vas campo a través. Si te quedas tirado sin dinero, una grúa te lleva a la gasolinera más cercana.

Y cuidado con lo que te encuentras: edificios, árboles y surtidores son **sólidos**. Un roce en diagonal apenas frena, pero empotrarte de morro para el camión en seco y le hace daño — y llegar con el camión destrozado te recorta el pago. Un árbol duele bastante menos que un edificio.

---

## Cómo está organizado

La regla es que **cada capa solo depende de las de abajo**:

```
main.py            arranque, nada más

core/              infraestructura
  app.py           ventana y bucle principal
  scene.py         escenas y sus transiciones
  context.py       dependencias compartidas de una partida
  events.py        bus de eventos
  save.py          guardar y cargar
  mathutils.py     geometría

domain/            REGLAS PURAS — no importa ursina, se testea sin ventana
  state.py         dinero, gasolina, desgaste, mejoras
  truck_physics.py conducción
  jobs.py          generación de encargos y cálculo de pagos
  roads.py         red de carreteras
  layout.py        dónde va cada edificio y cada árbol
  collision.py     obstáculos, rejilla espacial y resolución de choques

systems/           una mecánica por archivo
  driving.py  collision.py  fuel.py  damage.py  jobs.py  services.py

world/             lo que se ve en 3D
  builder.py  truck_view.py  camera_rig.py

ui/                HUD y paneles
  hud.py  panel.py  shop.py  jobboard.py  pause.py

content/data/      CONTENIDO EN JSON — editable sin programar
  cities.json  cargo.json  upgrades.json

tests/
```

`domain/` no importa `ursina`, `systems/`, `ui/` ni `world/`. Por eso se puede simular un viaje entero en un test en milisegundos.

---

## Cómo ampliarlo

### Añadir una ciudad

Edita `content/data/cities.json`:

```json
{
  "id": "manizales",
  "name": "Manizales",
  "pos": [80, 0, 60],
  "color": [0.7, 0.4, 0.6],
  "size": 0.8,
  "fuel_price": 2.1,
  "services": ["fuel", "repair", "shop"]
}
```

Y conéctala a la red en `"routes"`:

```json
["bogota", "manizales"]
```

Ya está. Aparece en el mundo, en el minimapa y en los encargos. **Sin tocar código.**

> `color` va en floats de 0.0 a 1.0, no de 0 a 255. Si te equivocas, el juego te lo dice al arrancar con el valor correcto ya dividido.

### Añadir un tipo de carga

`content/data/cargo.json`. `weight` afecta a la aceleración, la frenada, el giro y el consumo. `fragile` sube el castigo por conducir mal.

### Añadir una mejora

`content/data/upgrades.json`. El campo `effect` tiene que ser uno de: `capacity`, `engine`, `fuel_efficiency`, `tank`, `brakes`, `chassis`. La tienda la muestra sola, con su nivel, su precio escalado y su tope.

### Añadir una mecánica nueva

Crea un sistema en `systems/`:

```python
from systems.base import System
from core.events import Events

class WeatherSystem(System):
    name = "weather"

    def start(self, ctx):
        self._sub = ctx.bus.on(Events.JOB_DELIVERED, self._on_delivery)

    def update(self, dt, ctx):
        ...

    def stop(self, ctx):
        ctx.bus.off(Events.JOB_DELIVERED, self._sub)
```

Y regístralo en la lista de `scenes/drive_scene.py`. No hay que tocar ningún sistema existente: se comunican por el bus de eventos.

---

## Tests

```bash
python tests/test_domain.py     # reglas del juego, sin ventana, <1 s
python tests/test_collision.py  # choques y trazado del mundo, sin ventana
python tests/smoke_test.py      # arranca de verdad, conduce y comprueba el ciclo entero
python tests/screenshot.py x.png  # captura una imagen para revisar el aspecto
```

Si tienes pytest: `python -m pytest tests/test_domain.py -q`.

Muchos tests están escritos como **regresiones de bugs concretos** que tenía la versión anterior, y el nombre lo dice: `test_create_job_no_se_cuelga_si_nada_cabe`, `test_el_bono_esta_acotado`, `test_no_se_sale_del_mundo`.

---

## Nota sobre la versión de ursina

El proyecto está fijado a **ursina 8.x** en `requirements.txt`, y no es un capricho.

En ursina 5, `color.rgb(230, 140, 60)` tomaba enteros de 0 a 255. Desde ursina 6, `color.rgb()` espera floats de 0.0 a 1.0 y **no normaliza**: devuelve `Color(230.0, 140.0, 60.0)`, que la tarjeta recorta a 1.0. El código heredado usaba esa forma en 35 sitios, así que todo el juego se veía blanco quemado y todas las transparencias salían opacas — sin un solo error en consola.

La equivalencia 0-255 ahora es `color.rgb32()` / `color.rgba32()`, que es lo que usa el proyecto. Si algún día subes de major de ursina, revisa esto primero.
