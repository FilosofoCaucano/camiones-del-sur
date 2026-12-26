"""
El juego en español, inglés y portugués
=======================================
El español está escrito en el código y en `content/data/`, y sirve de clave:
t("Taller") devuelve "Taller", "Workshop" o "Oficina".

`tests/test_idiomas.py` falla si a algún texto le falta su versión.
"""
from __future__ import annotations

import locale
import os
import sys
from pathlib import Path

IDIOMAS = {"es": "Español", "en": "English", "pt": "Português"}

actual = "es"
faltan: set[str] = set()       # lo que se pidió y no está en TEXTOS
_archivo: Path | None = None   # dónde se recuerda el idioma elegido


def poner(codigo: str) -> None:
    """Cambia el idioma y, si hay dónde, lo recuerda para la próxima vez."""
    global actual
    actual = codigo if codigo in IDIOMAS else "es"
    if _archivo is None:
        return
    try:
        _archivo.parent.mkdir(parents=True, exist_ok=True)
        _archivo.write_text(actual, encoding="utf-8")
    except OSError as e:
        print(f"[idioma] No se pudo guardar: {e}")


def recordar_en(carpeta: Path) -> None:
    """Empieza en el idioma de la última vez; si es la primera, en el del equipo."""
    global _archivo
    _archivo = None
    archivo = Path(carpeta) / "idioma.txt"
    try:
        codigo = archivo.read_text(encoding="utf-8").strip()
    except OSError:
        codigo = del_equipo()
    poner(codigo if codigo in IDIOMAS else "en")
    _archivo = archivo


def del_equipo() -> str:
    """El idioma de Windows o, en los demás sistemas, el de la variable LANG."""
    if sys.platform == "win32":
        import ctypes
        numero = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return locale.windows_locale.get(numero, "en")[:2]
    return os.environ.get("LANG", "en")[:2]


def t(texto: str, **datos) -> str:
    """El texto en el idioma actual, con sus datos puestos."""
    if texto not in TEXTOS:
        faltan.add(texto)
    elif actual != "es":
        texto = TEXTOS[texto][("en", "pt").index(actual)]
    return texto.format(**datos) if datos else texto


def miles(numero: float) -> str:
    """2227 -> 2.227, o 2,227 en inglés."""
    escrito = f"{int(round(numero)):,}"
    return escrito if actual == "en" else escrito.replace(",", ".")


def decimal(numero: float) -> str:
    """3.14 -> 3,1, o 3.1 en inglés."""
    escrito = f"{numero:.1f}"
    return escrito if actual == "en" else escrito.replace(".", ",")


# español: (inglés, portugués)
TEXTOS: dict[str, tuple[str, str]] = {
    # El menú
    "De los cafetales al Pacífico": ("From the coffee hills to the Pacific", "Dos cafezais ao Pacífico"),
    "Maneja la red neuronal": ("The neural network is driving", "A rede neural está dirigindo"),
    "Maneja la red": ("Network driving", "A rede dirige"),
    "Vuelves a manejar tú": ("You are driving again", "Você voltou a dirigir"),
    "Escoge primero un encargo, con J": ("Choose a job first, with J", "Escolha primeiro um frete, com J"),
    "La red arranca desde la vía": ("The network starts from the road", "A rede começa na estrada"),
    "Listo el encargo: el volante es tuyo": ("Job done: the wheel is yours", "Frete entregue: o volante é seu"),
    "No hay carretera hasta allá": ("No road goes there", "Não há estrada até lá"),
    "Lleva la carga por toda Colombia": ("Haul cargo all over Colombia", "Leve a carga por toda a Colômbia"),
    "Seguir la partida": ("Continue", "Continuar o jogo"),
    "Partida nueva": ("New game", "Novo jogo"),
    "Salir": ("Quit", "Sair"),
    # El tablero
    "Gasolina": ("Fuel", "Combustível"),
    "Estado": ("Condition", "Estado"),
    "{hay} de {cabe} L": ("{hay} of {cabe} L", "{hay} de {cabe} L"),
    "{n} %": ("{n}%", "{n}%"),
    "Sin encargo": ("No job", "Sem frete"),
    "Pulsa J para escoger uno": ("Press J to pick one", "Aperte J para escolher um"),
    "{n} toneladas, paga {precio}": ("{n} tonnes, pays {precio}", "{n} toneladas, paga {precio}"),
    "Recoge: {carga}": ("Pick up: {carga}", "Busque: {carga}"),
    "En la plaza de {ciudad}": ("At the square in {ciudad}", "Na praça de {ciudad}"),
    "Entrega: {carga}": ("Deliver: {carga}", "Entregue: {carga}"),
    "De {origen} a {destino}": ("From {origen} to {destino}", "De {origen} a {destino}"),
    "a {n} m": ("{n} m away", "a {n} m"),
    "En la vía": ("On the road", "Na pista"),
    "Fuera de la vía": ("Off the road", "Fora da pista"),
    "Repostar {precio}": ("Refuel {precio}", "Abastecer {precio}"),
    "Reparar {precio}": ("Repair {precio}", "Consertar {precio}"),
    "Taller": ("Workshop", "Oficina"),
    "Encargos": ("Jobs", "Fretes"),
    "W acelerar    S frenar    A y D girar    Mayús freno de mano": (
        "W accelerate    S brake    A and D steer    Shift handbrake",
        "W acelerar    S frear    A e D virar    Shift freio de mão"),
    "J encargos    I piloto automático    C cámara    P foto    F5 guardar    Esc pausa": (
        "J jobs    I autopilot    C camera    P photo    F5 save    Esc pause",
        "J fretes    I piloto automático    C câmera    P foto    F5 salvar    Esc pausa"),
    # Los encargos
    "Haz clic en uno para aceptarlo. J o Esc para cerrar.": (
        "Click one to accept it. J or Esc to close.", "Clique em um para aceitar. J ou Esc para fechar."),
    "Tu camión carga hasta {n} toneladas": ("Your truck carries up to {n} tonnes", "Seu caminhão leva até {n} toneladas"),
    "Ya tienes un encargo en curso.\nEntrégalo, o abandónalo con K, para aceptar otro.": (
        "You already have a job.\nDeliver it, or drop it with K, to take another.",
        "Você já tem um frete em andamento.\nEntregue, ou abandone com K, para aceitar outro."),
    "Aquí no hay encargos ahora mismo.": ("There are no jobs here right now.", "Não há fretes aqui agora."),
    "{metros} metros en {segundos} segundos": ("{metros} metres in {segundos} seconds", "{metros} metros em {segundos} segundos"),
    "Ya tienes un encargo en curso": ("You already have a job", "Você já tem um frete em andamento"),
    "Encargo aceptado. Recoge en {ciudad}": ("Job accepted. Pick up in {ciudad}", "Frete aceito. Busque em {ciudad}"),
    "Encargo abandonado: {precio}": ("Job dropped: {precio}", "Frete abandonado: {precio}"),
    "Carga lista: {carga}. Rumbo a {ciudad}": ("Loaded: {carga}. Head for {ciudad}", "Carga pronta: {carga}. Rumo a {ciudad}"),
    "Se acabó el tiempo: la entrega paga la mitad": ("Time is up: the delivery pays half", "O tempo acabou: a entrega paga a metade"),
    "Entregado en {ciudad}: +{precio}": ("Delivered in {ciudad}: +{precio}", "Entregue em {ciudad}: +{precio}"),
    "Ninguna carga cabe en el camión: la más ligera pesa {peso} t y la capacidad es {capacidad} t.": (
        "No cargo fits in the truck: the lightest weighs {peso} t and it carries {capacidad} t.",
        "Nenhuma carga cabe no caminhão: a mais leve pesa {peso} t e a capacidade é {capacidad} t."),
    "Hacen falta al menos 2 ciudades para generar un trabajo": (
        "At least 2 cities are needed to create a job", "São necessárias pelo menos 2 cidades para criar um frete"),
    "No se pudo generar ninguna oferta de trabajo": ("No job could be created", "Não foi possível criar nenhum frete"),
    # Las cargas
    "Electrónicos": ("Electronics", "Eletrônicos"),
    "Alimentos": ("Food", "Alimentos"),
    "Madera": ("Timber", "Madeira"),
    "Minería": ("Ore", "Minério"),
    "Combustible": ("Fuel", "Combustível"),
    "Maquinaria pesada": ("Heavy machinery", "Máquinas pesadas"),
    # El taller
    "Haz clic en una mejora para comprarla. T o Esc para cerrar.": (
        "Click an upgrade to buy it. T or Esc to close.", "Clique em uma melhoria para comprar. T ou Esc para fechar."),
    "Al máximo": ("Maxed out", "No máximo"),
    "El camión está impecable": ("The truck is in perfect shape", "O caminhão está impecável"),
    "El tanque está lleno": ("The tank is full", "O tanque está cheio"),
    "Capacidad de carga": ("Load capacity", "Capacidade de carga"),
    "Permite aceptar cargas más pesadas.": ("Lets you take heavier cargo.", "Permite aceitar cargas mais pesadas."),
    "Motor": ("Engine", "Motor"),
    "Sube la velocidad máxima y la aceleración.": ("Raises top speed and acceleration.", "Aumenta a velocidade máxima e a aceleração."),
    "Eficiencia de combustible": ("Fuel efficiency", "Economia de combustível"),
    "Reduce el gasto de gasolina por kilómetro.": ("Burns less fuel per kilometre.", "Reduz o gasto de combustível por quilômetro."),
    "Depósito ampliado": ("Bigger tank", "Tanque ampliado"),
    "Aumenta los litros que caben en el tanque.": ("Holds more litres of fuel.", "Aumenta os litros que cabem no tanque."),
    "Frenos reforzados": ("Stronger brakes", "Freios reforçados"),
    "Frena antes, sobre todo cargado.": ("Stops sooner, above all when loaded.", "Freia antes, principalmente carregado."),
    "Chasis reforzado": ("Stronger chassis", "Chassi reforçado"),
    "El camión aguanta más golpes y se desgasta menos.": (
        "The truck takes more hits and wears less.", "Aguenta mais batidas e se desgasta menos."),
    "Ya está al máximo nivel": ("It is already at the top level", "Já está no nível máximo"),
    "No tienes suficiente dinero": ("You do not have enough money", "Você não tem dinheiro suficiente"),
    "{mejora} nivel {n}": ("{mejora} level {n}", "{mejora} nível {n}"),
    "El tanque ya está lleno": ("The tank is already full", "O tanque já está cheio"),
    "No te alcanza ni para un litro": ("You cannot afford a single litre", "Seu dinheiro não dá nem para um litro"),
    "{n} litros por {precio}": ("{n} litres for {precio}", "{n} litros por {precio}"),
    "Reparar cuesta {precio}": ("The repair costs {precio}", "O conserto custa {precio}"),
    "Camión reparado por {precio}": ("Truck repaired for {precio}", "Caminhão consertado por {precio}"),
    "Párate en una gasolinera para repostar": ("Stop at a petrol station to refuel", "Pare em um posto para abastecer"),
    "Párate en un taller para reparar": ("Stop at a workshop for repairs", "Pare em uma oficina para consertar"),
    "El taller está en las ciudades grandes": ("The workshop is in the big cities", "A oficina fica nas cidades grandes"),
    # En la carretera
    "un edificio": ("a building", "um prédio"),
    "una tienda": ("a shop", "uma loja"),
    "un surtidor": ("a fuel pump", "uma bomba"),
    "un pilar": ("a pillar", "um pilar"),
    "un árbol": ("a tree", "uma árvore"),
    "un obstáculo": ("an obstacle", "um obstáculo"),
    "¡Choque contra {cosa}!": ("You hit {cosa}!", "Batida contra {cosa}!"),
    "¡Golpe!": ("Bump!", "Batida!"),
    "Sin combustible. Lo más cerca: {sitio} ({n} m)": ("Out of fuel. Nearest stop: {sitio} ({n} m)", "Sem combustível. O mais perto: {sitio} ({n} m)"),
    "Queda poca gasolina. {sitio} está a {n} m": ("Low on fuel. {sitio} is {n} m away", "Pouco combustível. {sitio} está a {n} m"),
    "Grúa gratuita hasta {sitio} (+12 L)": ("Free tow to {sitio} (+12 L)", "Guincho grátis até {sitio} (+12 L)"),
    "Persecución": ("Chase", "Perseguição"),
    "Lejana": ("Far", "Distante"),
    "Cabina": ("Cab", "Cabine"),
    "Cámara: {nombre}": ("Camera: {nombre}", "Câmera: {nombre}"),
    "Partida cargada": ("Game loaded", "Jogo carregado"),
    "Partida guardada": ("Game saved", "Jogo salvo"),
    "Foto guardada en {carpeta}": ("Photo saved in {carpeta}", "Foto salva em {carpeta}"),
    # La pausa
    "Pausa": ("Paused", "Pausa"),
    "Esc para seguir conduciendo": ("Esc to keep driving", "Esc para continuar dirigindo"),
    "Seguir conduciendo": ("Keep driving", "Continuar dirigindo"),
    "Guardar partida": ("Save game", "Salvar jogo"),
    "Volver al menú": ("Back to the menu", "Voltar ao menu"),
    "Salir del juego": ("Quit the game", "Sair do jogo"),
    "Entregas: {n}     Fallidas: {f}": ("Delivered: {n}     Failed: {f}", "Entregas: {n}     Perdidas: {f}"),
    "Recorrido: {km} km     Ganado: {precio}": ("Driven: {km} km     Earned: {precio}", "Percorrido: {km} km     Ganho: {precio}"),
}
