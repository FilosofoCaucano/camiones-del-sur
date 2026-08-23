from config.settings import STARTING_MONEY, FUEL_MAX, REPAIR_COST


class GameState:
    """Guarda todo el progreso económico y mecánico del jugador."""

    def __init__(self):
        self.money = STARTING_MONEY

        self.fuel         = FUEL_MAX
        self.max_fuel     = FUEL_MAX
        self.fuel_consumption = 0.006

        self.maintenance     = 100.0
        self.max_maintenance = 100.0
        self.repair_cost     = REPAIR_COST

        self.truck_capacity = 40
        self.current_job    = None
        self.mode           = "playing"   # "playing" | "shop"

        self.upgrades = {
            "capacity":       {"level": 1, "cost": 300, "increment": 10},
            "speed":          {"level": 1, "cost": 250, "increment": 5.0},
            "fuel_efficiency":{"level": 1, "cost": 200, "reduction": 0.001},
        }

    def repair_truck(self):
        if self.money >= self.repair_cost and self.maintenance < self.max_maintenance:
            self.money        -= self.repair_cost
            self.maintenance   = self.max_maintenance
