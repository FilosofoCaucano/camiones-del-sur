"""
Generación de trabajos
======================
Crea encargos de transporte y calcula lo que se paga por ellos.

Cambios respecto al original:
  - Se acabó el `while True` sin salida. Antes, si ninguna carga cabía en el
    camión, el juego se colgaba en un bucle infinito sin traza ninguna.
  - El pago tiene en cuenta la distancia y el peso, no es un número fijo.
  - El bono por llegar pronto está acotado. Antes se sumaba `reward + bonus`
    con un bonus que podía valer casi otro `reward` entero: se cobraba hasta
    el 180% y la economía se rompía sola.
  - Entregar tarde o con el camión destrozado paga menos.
  - Se genera una oferta de varios trabajos para poder elegir, en vez de
    imponer uno.
"""
from __future__ import annotations

import random

from config.settings import EconomyConfig
from content.loader import CargoType, City, Content
from core.idiomas import t
from core.mathutils import clamp, dist2d
from domain.state import Job


class NoJobAvailable(Exception):
    """No hay ninguna combinación válida de carga y ciudades."""


def affordable_cargo(content: Content, capacity: float) -> list[CargoType]:
    """Cargas que caben en el camión. Si ninguna cabe, la lista viene vacía."""
    return [c for c in content.cargo_list() if c.weight <= capacity]


def create_job(content: Content, capacity: float,
               economy: EconomyConfig,
               rng: random.Random | None = None,
               from_city: str | None = None) -> Job:
    """
    Genera un trabajo. Si `from_city` se indica, sale de ahí — así el
    siguiente encargo empieza donde acabó el anterior y no hace falta
    teletransportar al jugador.
    """
    rng = rng or random

    options = affordable_cargo(content, capacity)
    if not options:
        lightest = content.lightest_cargo_weight
        raise NoJobAvailable(
            t("Ninguna carga cabe en el camión: la más ligera pesa {peso} t y la capacidad es {capacidad} t.",
              peso=lightest, capacidad=capacity))

    cities = content.city_list()
    if len(cities) < 2:
        raise NoJobAvailable(t("Hacen falta al menos 2 ciudades para generar un trabajo"))

    # Ciudad de salida
    if from_city is not None and from_city in content.cities:
        start = content.city(from_city)
    else:
        start = rng.choice(cities)

    # Destino: cualquiera menos la de salida
    destinations = [c for c in cities if c.id != start.id]
    end = rng.choice(destinations)

    cargo = rng.choice(options)
    distance = dist2d(start.x, start.z, end.x, end.z)

    return Job(
        cargo_id=cargo.id,
        cargo_name=cargo.name,
        weight=cargo.weight,
        fragile=cargo.fragile,
        start_city=start.id,
        end_city=end.id,
        start_pos=start.pos,
        end_pos=end.pos,
        distance=distance,
        reward=compute_reward(cargo, distance),
        time_limit=compute_time_limit(cargo, distance),
        timer=compute_time_limit(cargo, distance),
    )


def create_job_offers(content: Content, capacity: float,
                      economy: EconomyConfig,
                      count: int = 3,
                      rng: random.Random | None = None,
                      from_city: str | None = None) -> list[Job]:
    """Varias ofertas distintas entre las que elegir, salidas de la misma ciudad."""
    rng = rng or random
    offers: list[Job] = []
    seen: set[tuple[str, str]] = set()

    # Intentos acotados: nunca un bucle abierto.
    for _ in range(count * 8):
        if len(offers) >= count:
            break
        job = create_job(content, capacity, economy, rng, from_city)
        key = (job.cargo_id, job.end_city)
        if key in seen:
            continue
        seen.add(key)
        offers.append(job)

    if not offers:
        raise NoJobAvailable(t("No se pudo generar ninguna oferta de trabajo"))
    return offers


def compute_reward(cargo: CargoType, distance: float) -> int:
    """Pago base: la carga vale algo por sí misma y algo por kilómetro."""
    per_unit = 0.9 + cargo.weight * 0.04
    return int(round(cargo.base_reward + distance * per_unit))


def compute_time_limit(cargo: CargoType, distance: float) -> float:
    """
    Tiempo concedido. El original daba `time_limit + distancia/8` para todas
    las cargas por igual; ahora las pesadas van más despacio y se les da más
    margen, que es lo coherente con que ahora el peso frena de verdad.
    """
    weight_factor = 1.0 + cargo.weight * 0.012
    return cargo.time_limit + (distance / 7.0) * weight_factor


def compute_payout(job: Job, economy: EconomyConfig,
                   condition_fraction: float) -> tuple[int, dict]:
    """
    Lo que se cobra al entregar, y el desglose para poder enseñarlo en pantalla.

    Devuelve (total, desglose).
    """
    base = job.reward
    breakdown = {"base": base}

    if job.expired:
        # Tarde: se cobra, pero mal. Antes llegar tarde no tenía consecuencia
        # ninguna porque el trabajo simplemente se reemplazaba.
        late = int(round(base * economy.late_penalty))
        breakdown["late_penalty"] = late - base
        total = late
    else:
        # Bono por puntualidad, acotado por max_time_bonus.
        bonus = int(round(base * economy.max_time_bonus * job.time_fraction))
        breakdown["time_bonus"] = bonus
        total = base + bonus

    # Llegar con el camión hecho polvo recorta el pago.
    if condition_fraction < 0.5:
        severity = 1.0 - clamp(condition_fraction / 0.5, 0.0, 1.0)
        penalty = int(round(total * economy.damage_payout_factor * severity))
        if penalty:
            breakdown["damage_penalty"] = -penalty
        total -= penalty

    total = max(0, total)
    breakdown["total"] = total
    return total, breakdown
