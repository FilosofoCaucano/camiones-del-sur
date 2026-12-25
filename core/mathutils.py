"""Ayudas de geometría en el plano XZ. Sin ursina: testeable."""
from __future__ import annotations

import math

from core.idiomas import miles


def dist2d(ax: float, az: float, bx: float, bz: float) -> float:
    """Distancia en el plano del suelo, ignorando la altura."""
    return math.hypot(ax - bx, az - bz)


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def move_towards(current: float, target: float, max_delta: float) -> float:
    """Acerca `current` a `target` como mucho `max_delta`, sin pasarse."""
    if abs(target - current) <= max_delta:
        return target
    return current + math.copysign(max_delta, target - current)


def heading_to(from_x: float, from_z: float, to_x: float, to_z: float) -> float:
    """Rumbo en grados hacia un punto, en la convención de ursina (0 = +Z)."""
    return math.degrees(math.atan2(to_x - from_x, to_z - from_z))


def angle_diff(a: float, b: float) -> float:
    """Diferencia de ángulos con signo, normalizada a [-180, 180]."""
    return (b - a + 180.0) % 360.0 - 180.0


def point_segment_distance(px: float, pz: float,
                           ax: float, az: float,
                           bx: float, bz: float) -> float:
    """
    Distancia de un punto al segmento AB. Es lo que permite saber si el
    camión va por el asfalto o se metió al campo.
    """
    dx, dz = bx - ax, bz - az
    len_sq = dx * dx + dz * dz
    if len_sq == 0.0:
        return dist2d(px, pz, ax, az)
    t = clamp(((px - ax) * dx + (pz - az) * dz) / len_sq, 0.0, 1.0)
    return dist2d(px, pz, ax + t * dx, az + t * dz)


def money(amount) -> str:
    """Plata con separador de miles: $2.227, o $2,227 en inglés."""
    signo = "-" if amount < 0 else ""
    return f"{signo}${miles(abs(amount))}"
