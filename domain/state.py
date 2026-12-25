"""
Estado de la partida
====================
Todo el progreso del jugador en un solo objeto serializable.

No importa ursina: se puede crear, mutar y comprobar en un test sin abrir
una ventana. Las mejoras ya no son un dict escrito a mano en el código,
salen del contenido (content/data/upgrades.json).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from config.settings import GameConfig
from content.loader import Content, UpgradeDef
from core.events import EventBus, Events
from core.idiomas import t
from core.mathutils import money


@dataclass
class Job:
    """Un encargo de transporte aceptado."""
    cargo_id: str
    cargo_name: str
    weight: float
    fragile: float
    start_city: str
    end_city: str
    start_pos: tuple[float, float, float]
    end_pos: tuple[float, float, float]
    distance: float
    reward: int
    time_limit: float
    timer: float
    picked_up: bool = False
    delivered: bool = False

    @property
    def time_fraction(self) -> float:
        if self.time_limit <= 0:
            return 0.0
        return max(0.0, self.timer / self.time_limit)

    @property
    def expired(self) -> bool:
        return self.timer <= 0.0


class GameState:
    """Progreso económico y mecánico del jugador."""

    def __init__(self, config: GameConfig, content: Content, bus: EventBus):
        self.config = config
        self.content = content
        self.bus = bus

        self._money = config.economy.starting_money

        # Combustible
        self.max_fuel = config.fuel.capacity
        self.fuel = self.max_fuel

        # Condición mecánica
        self.max_condition = config.damage.max_condition
        self.condition = self.max_condition

        # Capacidad de carga
        self.base_capacity = 40.0

        # Niveles de mejora: {id_mejora: nivel}. Nivel 1 = de fábrica.
        self.upgrade_levels: dict[str, int] = {u.id: 1 for u in content.upgrade_list()}

        self.current_job: Job | None = None

        # Estadísticas de la partida (alimentan el resumen final)
        self.stats = {
            "delivered": 0,
            "failed": 0,
            "distance": 0.0,
            "earned": 0,
            "spent": 0,
            "collisions": 0,
        }

    # ------------------------------------------------------------------
    # Dinero: siempre por aquí, para que el evento se emita siempre
    # ------------------------------------------------------------------
    @property
    def money(self) -> int:
        return self._money

    def add_money(self, amount: int, reason: str = "") -> None:
        amount = int(amount)
        if amount == 0:
            return
        self._money += amount
        if amount > 0:
            self.stats["earned"] += amount
        else:
            self.stats["spent"] += -amount
        self.bus.emit(Events.MONEY_CHANGED,
                      amount=amount, total=self._money, reason=reason)

    def can_afford(self, cost: int) -> bool:
        return self._money >= cost

    def try_spend(self, cost: int, reason: str = "") -> bool:
        """Gasta si alcanza. Devuelve si se pudo."""
        if not self.can_afford(cost):
            self.bus.emit(Events.PURCHASE_DENIED, cost=cost, reason=reason)
            return False
        self.add_money(-cost, reason)
        return True

    # ------------------------------------------------------------------
    # Mejoras: los efectos se derivan del nivel, no se acumulan a mano
    # ------------------------------------------------------------------
    def level_of(self, upgrade_id: str) -> int:
        return self.upgrade_levels.get(upgrade_id, 1)

    def _bonus(self, effect: str) -> float:
        """Suma de incrementos de todas las mejoras con ese efecto."""
        total = 0.0
        for upg in self.content.upgrade_list():
            if upg.effect == effect:
                total += upg.increment * (self.level_of(upg.id) - 1)
        return total

    def _upgrade_by_effect(self, effect: str) -> UpgradeDef | None:
        for upg in self.content.upgrade_list():
            if upg.effect == effect:
                return upg
        return None

    @property
    def capacity(self) -> float:
        return self.base_capacity + self._bonus("capacity")

    @property
    def engine_bonus(self) -> float:
        return self._bonus("engine")

    @property
    def brake_bonus(self) -> float:
        return self._bonus("brakes")

    @property
    def fuel_efficiency(self) -> float:
        """Multiplicador de consumo. Cada nivel resta un 10%, con suelo del 40%."""
        return max(0.40, 1.0 - self._bonus("fuel_efficiency"))

    @property
    def chassis_resistance(self) -> float:
        """Multiplicador de daño. Cada nivel resta un 18%, con suelo del 25%."""
        return max(0.25, 1.0 - self._bonus("chassis"))

    def refresh_tank_capacity(self) -> None:
        """Recalcula el tanque tras comprar la mejora, conservando lo que hay dentro."""
        self.max_fuel = self.config.fuel.capacity + self._bonus("tank")
        self.fuel = min(self.fuel, self.max_fuel)

    def upgrade_cost(self, upgrade_id: str) -> int | None:
        """Precio del siguiente nivel, o None si ya está al máximo."""
        upg = self.content.upgrades[upgrade_id]
        level = self.level_of(upgrade_id)
        if level >= upg.max_level:
            return None
        return upg.cost_at(level)

    def is_maxed(self, upgrade_id: str) -> bool:
        return self.level_of(upgrade_id) >= self.content.upgrades[upgrade_id].max_level

    def buy_upgrade(self, upgrade_id: str) -> bool:
        cost = self.upgrade_cost(upgrade_id)
        if cost is None:
            self.bus.emit(Events.NOTIFY, text=t("Ya está al máximo nivel"), kind="warn")
            return False
        if not self.try_spend(cost, reason=f"upgrade:{upgrade_id}"):
            self.bus.emit(Events.NOTIFY, text=t("No tienes suficiente dinero"), kind="warn")
            return False

        self.upgrade_levels[upgrade_id] += 1
        upg = self.content.upgrades[upgrade_id]
        if upg.effect == "tank":
            self.refresh_tank_capacity()

        self.bus.emit(Events.UPGRADE_BOUGHT,
                      upgrade_id=upgrade_id,
                      level=self.upgrade_levels[upgrade_id],
                      cost=cost)
        self.bus.emit(Events.NOTIFY,
                      text=t("{mejora} nivel {n}", mejora=t(upg.name),
                             n=self.upgrade_levels[upgrade_id]), kind="good")
        return True

    # ------------------------------------------------------------------
    # Combustible
    # ------------------------------------------------------------------
    @property
    def fuel_fraction(self) -> float:
        return self.fuel / self.max_fuel if self.max_fuel else 0.0

    def consume_fuel(self, litres: float) -> None:
        was_empty = self.fuel <= 0.0
        self.fuel = max(0.0, self.fuel - litres)
        if self.fuel <= 0.0 and not was_empty:
            self.bus.emit(Events.FUEL_EMPTY)

    def refuel_cost(self, price_per_liter: float) -> int:
        """Lo que costaría llenar el tanque ahora mismo."""
        return int(round((self.max_fuel - self.fuel) * price_per_liter))

    def refuel(self, price_per_liter: float) -> bool:
        """Reposta todo lo que se pueda pagar. Antes, sencillamente, no existía."""
        missing = self.max_fuel - self.fuel
        if missing <= 0.5:
            self.bus.emit(Events.NOTIFY, text=t("El tanque ya está lleno"), kind="warn")
            return False

        full_cost = int(round(missing * price_per_liter))
        if self.can_afford(full_cost):
            litres = missing
            cost = full_cost
        else:
            # Repostaje parcial: lo que dé el bolsillo. Así nunca te quedas atascado.
            litres = self._money / price_per_liter if price_per_liter > 0 else missing
            cost = int(self._money)
            if litres < 0.5:
                self.bus.emit(Events.NOTIFY, text=t("No te alcanza ni para un litro"), kind="bad")
                return False

        self.add_money(-cost, reason="refuel")
        self.fuel = min(self.max_fuel, self.fuel + litres)
        self.bus.emit(Events.TRUCK_REFUELED, litres=litres, cost=cost)
        self.bus.emit(Events.NOTIFY, text=t("{n} litros por {precio}", n=f"{litres:.0f}", precio=money(cost)),
                      kind="good")
        return True

    # ------------------------------------------------------------------
    # Condición mecánica
    # ------------------------------------------------------------------
    @property
    def condition_fraction(self) -> float:
        return self.condition / self.max_condition if self.max_condition else 0.0

    @property
    def is_broken(self) -> bool:
        return self.condition <= 0.0

    def apply_damage(self, amount: float, source: str = "") -> None:
        if amount <= 0:
            return
        amount *= self.chassis_resistance
        was_broken = self.is_broken
        self.condition = max(0.0, self.condition - amount)
        self.bus.emit(Events.TRUCK_DAMAGED, amount=amount, source=source,
                      condition=self.condition)
        if self.is_broken and not was_broken:
            self.bus.emit(Events.TRUCK_BROKEN)

    def repair_cost(self) -> int:
        """Reparar cuesta en proporción a lo roto que esté, con un mínimo."""
        missing = self.max_condition - self.condition
        if missing <= 0.5:
            return 0
        base = self.config.damage.repair_cost
        return max(10, int(round(base * missing / self.max_condition * 2.0)))

    def repair(self) -> bool:
        cost = self.repair_cost()
        if cost <= 0:
            self.bus.emit(Events.NOTIFY, text=t("El camión está impecable"), kind="warn")
            return False
        if not self.try_spend(cost, reason="repair"):
            self.bus.emit(Events.NOTIFY, text=t("Reparar cuesta {precio}", precio=money(cost)), kind="warn")
            return False
        self.condition = self.max_condition
        self.bus.emit(Events.TRUCK_REPAIRED, cost=cost)
        self.bus.emit(Events.NOTIFY, text=t("Camión reparado por {precio}", precio=money(cost)),
                      kind="good")
        return True

    # ------------------------------------------------------------------
    # Serialización para guardar/cargar
    # ------------------------------------------------------------------
    def to_dict(self) -> dict:
        job = self.current_job
        return {
            "money": self._money,
            "fuel": self.fuel,
            "max_fuel": self.max_fuel,
            "condition": self.condition,
            "base_capacity": self.base_capacity,
            "upgrade_levels": dict(self.upgrade_levels),
            "stats": dict(self.stats),
            "current_job": None if job is None else {
                "cargo_id": job.cargo_id,
                "start_city": job.start_city,
                "end_city": job.end_city,
                "timer": job.timer,
                "reward": job.reward,
                "picked_up": job.picked_up,
            },
        }

    def load_dict(self, data: dict) -> None:
        self._money = int(data.get("money", self._money))
        self.base_capacity = float(data.get("base_capacity", self.base_capacity))

        # Solo se aceptan mejoras que sigan existiendo en el contenido, por si
        # el JSON cambió entre partidas.
        for uid, level in data.get("upgrade_levels", {}).items():
            if uid in self.content.upgrades:
                cap = self.content.upgrades[uid].max_level
                self.upgrade_levels[uid] = max(1, min(int(level), cap))

        self.refresh_tank_capacity()
        self.max_fuel = float(data.get("max_fuel", self.max_fuel))
        self.fuel = min(float(data.get("fuel", self.fuel)), self.max_fuel)
        self.condition = min(float(data.get("condition", self.condition)), self.max_condition)
        self.stats.update(data.get("stats", {}))
