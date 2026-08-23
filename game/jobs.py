import math
import random

from data.cities import CITIES_INFO
from data.cargo import CARGO_TYPES


def create_job(truck_capacity):
    """Genera un nuevo trabajo de transporte entre dos ciudades aleatorias."""
    while True:
        start, end = random.sample(list(CITIES_INFO.keys()), 2)
        cargo = random.choice(CARGO_TYPES)
        if cargo["weight"] <= truck_capacity:
            p1 = CITIES_INFO[start]["pos"]
            p2 = CITIES_INFO[end]["pos"]
            distance = math.sqrt((p1[0]-p2[0])**2 + (p1[2]-p2[2])**2)
            time_bonus = int(distance / 8)
            return {
                "start":     start,
                "end":       end,
                "cargo":     cargo,
                "start_pos": p1,
                "end_pos":   p2,
                "timer":     cargo["time_limit"] + time_bonus,
                "max_timer": cargo["time_limit"] + time_bonus,
                "reward":    cargo["reward"],
                "delivered": False,
            }
