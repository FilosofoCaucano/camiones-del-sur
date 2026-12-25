"""
Configuración del juego
=======================
Una sola fuente de verdad. Antes había valores duplicados (por ejemplo
FUEL_CONSUMPTION vivía aquí Y hardcodeado en GameState, así que tocar este
archivo no hacía nada). Ahora todo el juego lee de aquí.

Son dataclasses y no constantes sueltas para poder crear variantes
(dificultad, modo arcade, tests) sin tocar el código que las consume.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class WindowConfig:
    title: str = "Camiones del Sur"
    width: int = 1280
    height: int = 720
    borderless: bool = False
    fullscreen: bool = False
    vsync: bool = True


@dataclass
class TruckConfig:
    """Física base del camión. El peso de la carga modula estos valores."""
    max_speed: float = 35.0          # unidades/s en vacío
    acceleration: float = 18.0       # unidades/s²
    friction: float = 10.0           # desaceleración al soltar el acelerador
    brake: float = 32.0              # freno activo
    turn_speed: float = 72.0         # grados/s a velocidad máxima
    reverse_ratio: float = 0.4       # marcha atrás = 40% de la máxima

    # --- Efecto del peso de la carga (lo que faltaba: la carga no pesaba) ---
    # Con la carga más pesada admisible, la aceleración cae a este factor.
    laden_accel_penalty: float = 0.45
    laden_speed_penalty: float = 0.80
    laden_brake_penalty: float = 0.60
    laden_turn_penalty: float = 0.70

    # --- Fuera del asfalto ---
    offroad_speed_factor: float = 0.45
    offroad_grip_factor: float = 0.70
    road_half_width: float = 5.0     # medio ancho del asfalto en unidades


@dataclass
class FuelConfig:
    capacity: float = 100.0
    consumption_per_unit: float = 0.006   # litros por unidad de distancia
    # Ir a tope gasta más que ir suave, como en un camión de verdad.
    speed_penalty: float = 0.8            # 0 = da igual la velocidad
    laden_penalty: float = 0.5            # 0 = da igual el peso
    price_per_liter: float = 2.0
    low_warning: float = 0.20             # avisa por debajo del 20%


@dataclass
class DamageConfig:
    max_condition: float = 100.0
    repair_cost: float = 50
    # El original quitaba 0.015/s: hacían falta ~1h51m para romper el camión.
    speeding_threshold: float = 0.85      # fracción de la velocidad máxima
    speeding_damage: float = 1.2          # puntos/s por ir pasado
    offroad_damage: float = 0.8           # puntos/s por ir campo a través
    collision_damage: float = 12.0        # puntos por choque
    # Un camión roto no se conduce igual.
    broken_speed_factor: float = 0.45


@dataclass
class EconomyConfig:
    starting_money: int = 500
    # El original pagaba reward + bonus donde bonus podía ser ~1x reward:
    # se cobraba hasta el 180%. Ahora el bono está acotado de verdad.
    max_time_bonus: float = 0.35          # como mucho +35% por llegar pronto
    late_penalty: float = 0.50            # entregar tarde paga la mitad
    failed_job_fine: int = 100            # fallar cuesta dinero (antes era gratis)
    damage_payout_factor: float = 0.30    # llegar con el camión hecho polvo paga menos


@dataclass
class CameraConfig:
    distance: float = 23.0
    height: float = 9.0
    smooth: float = 5.5
    look_height: float = 2.6
    fov: float = 54.0
    cockpit_fov: float = 78.0
    # Vistas disponibles, se rotan con la tecla C.
    modes: tuple = ("chase", "far", "cockpit")


@dataclass
class WorldConfig:
    terrain_size: float = 1400.0
    bounds: float = 640.0          # el camión no puede salir de aquí
    tree_count: int = 300
    tree_seed: int = 1337
    city_clear_radius: float = 60.0
    delivery_radius: float = 30.0
    city_service_radius: float = 35.0


@dataclass
class GameConfig:
    window: WindowConfig = field(default_factory=WindowConfig)
    truck: TruckConfig = field(default_factory=TruckConfig)
    fuel: FuelConfig = field(default_factory=FuelConfig)
    damage: DamageConfig = field(default_factory=DamageConfig)
    economy: EconomyConfig = field(default_factory=EconomyConfig)
    camera: CameraConfig = field(default_factory=CameraConfig)
    world: WorldConfig = field(default_factory=WorldConfig)
    debug_events: bool = False


# Instancia por defecto que usa el juego.
CONFIG = GameConfig()
