[![Portada: una maqueta facetada del proyecto](docs/cover.jpg)](https://main.dvp96gnnlun1.amplifyapp.com/proyectos/camiones-del-sur.html)

# Camiones del Sur

[![tests](https://github.com/FilosofoCaucano/camiones-del-sur/actions/workflows/tests.yml/badge.svg)](https://github.com/FilosofoCaucano/camiones-del-sur/actions/workflows/tests.yml)

**[Bájalo para Windows](https://github.com/FilosofoCaucano/camiones-del-sur/releases/latest/download/CamionesDelSur.exe)**, sin instalar nada. También puedes leer [la historia del proyecto, con imágenes](https://main.dvp96gnnlun1.amplifyapp.com/proyectos/camiones-del-sur.html).

> **English:** A 3D truck-driving game built with Python and Ursina: take a job, load the cargo, deliver it on time and upgrade the truck. The game rules live in a pure `domain/` layer that is tested without opening a window. The whole low-poly country is written by code as a few meshes, with no model files. Press *I* and a small neural network takes the wheel: it learned to drive by imitation and neuroevolution, and it delivered 119 of 120 jobs on two maps it had never seen ([how it works](#el-piloto-automático-es-una-red-neuronal), in Spanish). The game speaks English, Spanish and Portuguese: it opens in the language of the computer, and the *ES EN PT* buttons in the menu change it. The rest of this page is in Spanish.

> **Português:** Um jogo de caminhões em 3D feito com Python e Ursina: aceite um frete, busque a carga, entregue no prazo e melhore o caminhão. Aperte *I* e uma pequena rede neural assume o volante: aprendeu a dirigir por imitação e neuroevolução. O jogo fala português, espanhol e inglês: abre no idioma do computador, e os botões *ES EN PT* do menu o trocam. O resto desta página está em espanhol.

![El camión llega a Bogotá con la carga; al fondo, la columna de luz que marca la plaza](docs/captura.jpg)

Simulador de transporte por carretera hecho con [ursina](https://www.ursinaengine.org/) (Python + Panda3D). Escoges un encargo, conduces hasta la ciudad donde está la mercancía, la cargas, la llevas a su destino y cobras. Con lo que ganas mejoras el camión.

| | |
|---|---|
| ![El menú, con el camión en la plaza de Bogotá](docs/menu.jpg) | ![El tablón de encargos](docs/encargos.jpg) |

---

## Cómo jugar

Con el ejecutable: ábrelo y ya. Windows puede avisar que el programa no está firmado; en ese caso, *Más información* y *Ejecutar de todas formas*.

Desde el código, con Python 3.10 o más nuevo:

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
| `I` | Entregarle el volante a la red neuronal, o quitárselo |
| `K` | Abandonar el encargo actual (con multa) |
| `F5` | Guardar |
| `P` | Tomar una foto |
| `ESC` | Pausa |

En el menú se escoge el mapa: **Colombia** o **Valle del Cauca**, que es el de [Carga Brava](https://github.com/FilosofoCaucano/carga-brava) a la escala de este juego.

### El ciclo de juego

1. Párate en una ciudad y pulsa `J` para ver los encargos.
2. Acepta uno. **Conduce** hasta la ciudad de origen: no hay teletransporte.
3. Párate en la plaza de la ciudad, donde está la columna de luz azul, para cargar. Ahí arranca el cronómetro.
4. Lleva la carga a la columna dorada y párate en esa plaza para entregar.
5. Cobras. Llegar pronto suma, llegar tarde resta, y llegar con el camión destrozado resta más.

Cuidado con la gasolina: el consumo sube con la velocidad, con el peso y si vas campo a través. Si te quedas tirado sin dinero, una grúa te lleva a la gasolinera más cercana.

Y cuidado con lo que te encuentras: edificios, árboles y surtidores son **sólidos**. Un roce en diagonal apenas frena, pero empotrarte de morro para el camión en seco y le hace daño — y llegar con el camión destrozado te recorta el pago. Un árbol duele bastante menos que un edificio.

---

## El piloto automático es una red neuronal

![La red maneja de Tuluá a Sevilla; en el tablero se encienden sus 16 neuronas](docs/piloto.jpg)

Con `I`, el camión se maneja solo hasta entregar el encargo. Por dónde ir lo decide un algoritmo clásico, el camino más corto por las carreteras. **Cómo manejar** lo decide una red de 306 pesos, que mira 16 números (dónde está la vía más adelante, la velocidad, la carga, lo que falta) y mueve el volante y el pedal.

Aprendió en dos etapas, con [`ia/entrenar.py`](ia/entrenar.py) y solo numpy:

1. **Imitación.** Copia a un chofer de reglas que apunta a la vía y frena en las curvas.
2. **Neuroevolución.** CMA-ES prueba 48 redes por generación en rutas inventadas y se queda con las que mejor manejan. Bastaron 180 generaciones.

Los mapas del juego no aparecen en la escuela: son el examen. Son 60 encargos completos en cada uno, con choques, daño y reloj ([`ia/examen.py`](ia/examen.py)):

| Mapa | Quién maneja | Entregas a tiempo | Choques por encargo | Estado del camión al llegar |
|---|---|---:|---:|---:|
| Colombia | **La red** | **100 %** | **0,07** | **100 %** |
| | El chofer de reglas | 78 % | 9,03 | 76 % |
| Valle del Cauca | **La red** | **98 %** | **1,00** | **96 %** |
| | El chofer de reglas | 83 % | 11,17 | 78 % |

El único encargo que la red no entregó, de los 120, fue uno del Valle: se quedó atascada en Riofrío.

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
  idiomas.py       los textos en inglés y portugués; el español va en el código
  mathutils.py     geometría

domain/            REGLAS PURAS — no importa ursina, se testea sin ventana
  state.py         dinero, gasolina, desgaste, mejoras
  truck_physics.py conducción
  jobs.py          generación de encargos y cálculo de pagos
  roads.py         red de carreteras
  piloto.py        la red neuronal que maneja, y la ruta que sigue
  layout.py        dónde va cada edificio y cada árbol
  collision.py     obstáculos, rejilla espacial y resolución de choques

systems/           una mecánica por archivo
  driving.py  collision.py  fuel.py  damage.py  jobs.py  services.py

world/             lo que se ve en 3D
  mesh.py          escribe caras en una sola malla
  shader.py        la luz del sol y la bruma
  builder.py       terreno, carreteras, pueblos y gasolineras
  buildings.py     casas, iglesias y edificios
  nature.py        árboles, cultivos, montañas, mar y cielo
  truck_view.py    la tractomula
  camera_rig.py    las tres cámaras

ui/                tablero y paneles
  theme.py  hud.py  panel.py  shop.py  jobboard.py  pause.py

content/data/      CONTENIDO EN JSON — editable sin programar
  cities.json  valle.json  cargo.json  upgrades.json  piloto.json

ia/                LA ESCUELA DE MANEJO
  entrenar.py  examen.py

tests/
```

`domain/` no importa `ursina`, `systems/`, `ui/` ni `world/`. Por eso se puede simular un viaje entero en un test en milisegundos.

---

## Cómo ampliarlo

### Añadir una ciudad

Edita `content/data/cities.json`, o `valle.json` para el otro mapa:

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

Ya está. Aparece en el mundo, en el minimapa y en los encargos. **Sin tocar código.** Si añades una carga o una mejora, su nombre en inglés y portugués va en `core/idiomas.py`; una prueba avisa si falta.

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

## El mundo se dibuja solo

No hay ni un modelo 3D en el repositorio: las casas, la iglesia, los cafetales, las montañas y la tractomula son código que escribe triángulos en una lista (`world/mesh.py`).

La primera versión creaba un objeto por pieza y una esfera de miles de caras por árbol, y al final lo fundía todo. Medido en el mismo portátil, sin tarjeta gráfica aparte:

| | Antes | Ahora |
|---|---|---|
| Armar el mundo | 27 s | 1,2 s |
| Triángulos | 302.000 | 122.000 |
| Cuadros por segundo, sin límite de pantalla | 48 | 65 |

Lo que se ve y lo que choca salen del mismo trazado (`domain/layout.py`), y hay pruebas que revisan que ninguna casa se salga de su huella.

---

## Tests

```bash
python -m pytest tests -q         # reglas, choques y mundo, sin ventana, unos 3 s
python tests/smoke_test.py        # abre el juego, conduce y comprueba el ciclo entero
python tests/screenshot.py x.png  # una foto; también: menu, encargos, taller, pausa; y es, en, pt
python main.py --comprobar        # arranca todo sin ventana y sale
```

En cada cambio, GitHub corre las pruebas, conduce el juego en una pantalla virtual y arma el ejecutable de Windows.

Muchas pruebas están escritas como **regresiones de errores concretos** de la versión anterior, y el nombre lo dice: `test_create_job_no_se_cuelga_si_nada_cabe`, `test_el_bono_esta_acotado`, `test_no_se_sale_del_mundo`.

---

## Nota sobre la versión de ursina

El proyecto está fijado a **ursina 8.x** en `requirements.txt`, y no es un capricho.

En ursina 5, `color.rgb(230, 140, 60)` tomaba enteros de 0 a 255. Desde ursina 6, `color.rgb()` espera floats de 0.0 a 1.0 y **no normaliza**: devuelve `Color(230.0, 140.0, 60.0)`, que la tarjeta recorta a 1.0. El código heredado usaba esa forma en 35 sitios, así que todo el juego se veía blanco quemado y todas las transparencias salían opacas — sin un solo error en consola.

La equivalencia 0-255 ahora es `color.rgb32()` / `color.rgba32()`, que es lo que usa el proyecto. Si algún día subes de major de ursina, revisa esto primero.

---

## Créditos

Letras [Rubik](https://github.com/googlefonts/rubik) y [Atkinson Hyperlegible Next](https://www.brailleinstitute.org/freefont/), ambas con licencia SIL Open Font (los textos están en `assets/fonts/`). El código es MIT.
