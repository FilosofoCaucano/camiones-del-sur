"""
La escuela de manejo
====================
Entrena la red de `domain/piloto.py` en dos etapas, como un chofer de verdad:

  1. **Imita.** Mira manejar a un chofer de reglas (`profesor`), que apunta a la
     vía más adelante y frena en las curvas, y aprende a hacer lo mismo.
  2. **Se suelta.** Neuroevolución: CMA-ES prueba 48 redes por generación en
     rutas inventadas, se queda con las que mejor manejan y de ahí saca las
     siguientes. Aquí aprende lo que el profesor no sabe, como devolverse en
     una plaza estrecha.

    pip install numpy
    python ia/entrenar.py --minutos 6

Las rutas de la escuela son al azar (ángulos, distancias, tamaño del pueblo,
carga, mejoras del motor y de los frenos). El mapa del juego no aparece nunca:
queda para el examen, `python ia/examen.py`.

La física es la misma de `domain/truck_physics.py`, escrita para mover miles
de camiones a la vez. `tests/test_piloto.py` comprueba que coincidan.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np  # noqa: E402

from config.settings import CONFIG  # noqa: E402
from domain.collision import truck_samples  # noqa: E402
from domain.layout import CITY_BLOCKS  # noqa: E402
from domain.piloto import ENTRADAS, GIRO_POR_SEGUNDO, LLEGADA, MIRADAS, OCULTAS, PESOS  # noqa: E402

T, D = CONFIG.truck, CONFIG.damage
N_PESOS = ENTRADAS * OCULTAS + OCULTAS + OCULTAS * 2 + 2
MANZANAS = np.array(CITY_BLOCKS, dtype=np.float64)
CHASIS = truck_samples()
DT = 0.1                       # diez decisiones por segundo; en el juego decide en cada cuadro
PACIENCIA = 12.0               # segundos sin avanzar antes de dar el viaje por perdido


def limites(carga, motor, frenos, asfalto):
    """Velocidad máxima, aceleración, freno y giro, como en TruckPhysics."""
    top = (T.max_speed + motor) * (1 - (1 - T.laden_speed_penalty) * carga) * np.where(asfalto, 1, T.offroad_speed_factor)
    acel = (T.acceleration + motor * 0.4) * (1 - (1 - T.laden_accel_penalty) * carga)
    freno = (T.brake + frenos) * (1 - (1 - T.laden_brake_penalty) * carga) * np.where(asfalto, 1, T.offroad_grip_factor)
    giro = T.turn_speed * (1 - (1 - T.laden_turn_penalty) * carga) * np.where(asfalto, 1, T.offroad_grip_factor)
    return np.maximum(1, top), np.maximum(0.5, acel), np.maximum(2, freno), np.maximum(5, giro)


def paso_fisico(x, z, rumbo, v, gas, frena, volante, top, acel, freno, giro, dt):
    """TruckPhysics.step para muchos camiones. Devuelve (x, z, rumbo, velocidad)."""
    con_gas = np.where(v < 0, np.minimum(0, v + freno * gas * dt), np.minimum(np.maximum(top, v), v + acel * gas * dt))
    con_freno = np.where(v > 0.2, np.maximum(0, v - freno * frena * dt), np.maximum(-top * T.reverse_ratio, v - acel * frena * dt))
    suelto = np.sign(v) * np.maximum(0, np.abs(v) - T.friction * dt)
    # Por encima del techo, el acelerador no recorta de golpe: eso lo hace la línea siguiente.
    con_gas = np.where((v >= 0) & (v + acel * gas * dt > top), top, con_gas)
    v = np.where(gas > 0, con_gas, np.where(frena > 0, con_freno, suelto))
    v = np.where(v > top, np.maximum(top, v - freno * 0.8 * dt), v)
    agarre = np.where(np.abs(v) > 0.5, np.minimum(1, np.abs(v) / top), 0)
    rumbo = rumbo + np.radians(volante * giro * agarre * dt * np.where(v >= 0, 1, -1))
    return x + np.sin(rumbo) * v * dt, z + np.cos(rumbo) * v * dt, rumbo, v


def rutas(rng, n, dificil):
    """n rutas de tres puntos al azar. `dificil` (0 a 1) abre los ángulos y los rumbos de salida."""
    a1 = rng.uniform(-math.pi, math.pi, n)
    a2 = a1 + rng.uniform(-1, 1, n) * math.radians(40 + 110 * dificil)
    l1, l2 = rng.uniform(110, 230, n), rng.uniform(110, 230, n)
    p0 = np.zeros((n, 2))
    p1 = p0 + np.stack([np.sin(a1), np.cos(a1)], 1) * l1[:, None]
    p2 = p1 + np.stack([np.sin(a2), np.cos(a2)], 1) * l2[:, None]
    P = np.stack([p0, p1, p2], 1)
    tam = rng.uniform(0.75, 1.0, (n, 3))
    # Sale de la plaza o llegando a ella, mirando a cualquier lado.
    r = rng.uniform(0, 26, n) * tam[:, 0]
    por = np.where(rng.random(n) < 0.5, a1, rng.uniform(-math.pi, math.pi, n))
    x, z = np.sin(por) * r, np.cos(por) * r
    fuera = r > 15  # lejos del centro solo se puede estar sobre la vía
    x, z = np.where(fuera, np.sin(a1) * r, x), np.where(fuera, np.cos(a1) * r, z)
    rumbo = a1 + rng.uniform(-1, 1, n) * math.pi * (0.25 + 0.75 * dificil)
    carga = np.where(rng.random(n) < 0.35, 0, rng.uniform(0, 1, n))
    cajas = P[:, :, None, :] + MANZANAS[None, None, :, :2] * tam[:, :, None, None]
    medio = np.broadcast_to(MANZANAS[:, 3:] / 2, cajas.shape).copy()
    # Un edificio encima de la carretera no existe, como en domain/layout.py.
    radio = np.hypot(MANZANAS[:, 3], MANZANAS[:, 4]) / 2
    for i in (0, 1):
        a, b = P[:, None, None, i], P[:, None, None, i + 1]
        k = np.clip(((cajas - a) * (b - a)).sum(-1) / ((b - a) ** 2).sum(-1), 0, 1)
        lejos = np.hypot(*np.moveaxis(cajas - a - (b - a) * k[..., None], -1, 0))
        medio[lejos < T.road_half_width + radio + 1.5] = -99
    return dict(P=P, tam=tam, x=x, z=z, rumbo=rumbo, carga=carga, cajas=cajas, medio=medio,
                motor=rng.choice([0, 0, 3, 6, 10], n), frenos=rng.choice([0, 0, 4, 8, 14], n))


def profesor(ve):
    """Un chofer de reglas: persecución pura y freno antes de la curva o de la llegada."""
    volante = np.clip(2.6 * ve[2] + 0.8 * ve[0], -1, 1)
    volante = np.where(ve[3] < 0, np.where(ve[2] >= 0, 1.0, -1.0), volante)
    curva = np.maximum(np.abs(ve[4]), np.abs(ve[2]))
    quiere = 0.84 * np.clip(1.15 - 1.0 * curva, 0.35, 1) * np.clip(ve[10] * 1.1 - 0.1, 0.05, 1)
    return volante, np.clip(6 * (quiere - ve[11]), -1, 1)


def simular(pesos, R, maestro=None):
    """
    Todas las redes en todas las rutas. Devuelve la nota de cada red (menos es
    mejor) y un resumen. Con `maestro`, conduce él y también devuelve lo visto.
    """
    m, n = len(pesos), len(R["x"])
    e, o = ENTRADAS, OCULTAS
    W1, b1 = pesos[:, :e * o].reshape(m, o, e), pesos[:, e * o:e * o + o, None]
    k = e * o + o
    W2, b2 = pesos[:, k:k + 2 * o].reshape(m, 2, o), pesos[:, k + 2 * o:, None]
    rep = lambda a: np.broadcast_to(a, (m,) + a.shape).reshape((m * n,) + a.shape[1:]).copy()
    P, tam, x, z, rumbo, carga, cajas, medio, motor, frenos = (rep(R[c]) for c in ("P", "tam", "x", "z", "rumbo", "carga", "cajas", "medio", "motor", "frenos"))
    q = np.arange(m * n)
    v, volante = np.zeros(m * n), np.zeros(m * n)
    tramo = np.zeros(m * n, int)
    U = P[:, 1:] - P[:, :-1]
    L = np.hypot(U[..., 0], U[..., 1])
    U = U / L[..., None]
    total = L.sum(1)
    vivo = np.ones(m * n, bool)
    tiempo, dano, afuera, sacude = (np.zeros(m * n) for _ in range(4))
    menos = total.copy()
    avance = np.zeros(m * n)          # cuándo fue la última vez que se acercó
    refer = total / 24 + 8
    maximo = refer * 2.2

    def al_tramo(i):
        dx, dz = x - P[q, i, 0], z - P[q, i, 1]
        s = dx * U[q, i, 0] + dz * U[q, i, 1]
        return s, dx * U[q, i, 1] - dz * U[q, i, 0]

    for _ in range(int(maximo.max() / DT)):
        s0, d0 = al_tramo(0 * tramo)
        s1, d1 = al_tramo(0 * tramo + 1)
        lejos0 = np.hypot(s0 - np.clip(s0, 0, L[:, 0]), d0)
        lejos1 = np.hypot(s1 - np.clip(s1, 0, L[:, 1]), d1)
        tramo = np.where((s0 >= L[:, 0]) | (lejos1 < lejos0), 1, tramo)
        s, desvio = np.where(tramo, s1, s0), np.where(tramo, d1, d0)
        s = np.clip(s, 0, L[q, tramo])
        falta = np.where(tramo, L[:, 1] - s, total - s)
        fx, fz = np.sin(rumbo), np.cos(rumbo)

        asfalto = (np.minimum(lejos0, lejos1) <= T.road_half_width)
        dn = np.hypot(P[:, :, 0] - x[:, None], P[:, :, 1] - z[:, None])
        ciudad = dn.argmin(1)
        asfalto |= dn[q, ciudad] < 46 * tam[q, ciudad]
        top, acel, freno, giro = limites(carga, motor, frenos, asfalto)

        ve = np.empty((e, m * n))
        for j, d in enumerate(MIRADAS):
            t = s + d
            otro = (tramo == 0) & (t > L[:, 0])
            i = np.where(otro, 1, tramo)
            t = np.minimum(np.where(otro, t - L[:, 0], t), L[q, i])
            dx, dz = P[q, i, 0] + U[q, i, 0] * t - x, P[q, i, 1] + U[q, i, 1] * t - z
            ve[2 * j] = np.clip((dx * fz - dz * fx) / d, -2, 2)
            ve[2 * j + 1] = np.clip((dx * fx + dz * fz) / d, -2, 2)
        cx, cz = P[q, ciudad, 0] - x, P[q, ciudad, 1] - z
        cerca = np.clip((100 - dn[q, ciudad]) / 40, 0, 1)
        ve[8] = np.clip(desvio / 10, -2, 2)
        ve[9] = np.tanh(falta / 50)
        ve[10] = np.minimum(1, falta / 20)
        ve[11] = v / top
        ve[12] = v / 35
        ve[13] = carga
        ve[14] = cerca * (cx * fz - cz * fx) / 40
        ve[15] = cerca * (cx * fx + cz * fz) / 40
        h = np.tanh(W1 @ ve.reshape(e, m, n).transpose(1, 0, 2) + b1)
        y = np.tanh(W2 @ h + b2)
        quiere, pedal = y[:, 0].ravel(), y[:, 1].ravel()
        if maestro is not None:
            quiere, pedal = profesor(ve)
            maestro.append((ve[:, vivo].copy(), quiere[vivo].copy(), pedal[vivo].copy()))
            quiere = np.clip(quiere + np.sin(tiempo * 0.9 + q) * 0.25, -1, 1)   # se desvía a propósito, para enseñar a corregir
        cambio = np.clip(quiere - volante, -GIRO_POR_SEGUNDO * DT, GIRO_POR_SEGUNDO * DT)
        volante = volante + cambio

        nx, nz, nr, nv = paso_fisico(x, z, rumbo, v, np.maximum(0, pedal), np.maximum(0, -pedal), volante, top, acel, freno, giro, DT)

        # Edificios: el que choca se queda donde estaba, frenado y con el golpe anotado.
        golpe = np.zeros(m * n, bool)
        cerca = np.nonzero(vivo & (dn[q, ciudad] < 62))[0]
        if len(cerca):
            c, mc = cajas[cerca, ciudad[cerca]], medio[cerca, ciudad[cerca]]
            sx, cz_ = np.sin(nr[cerca]), np.cos(nr[cerca])
            toca = np.zeros(len(cerca), bool)
            for largo, radio in CHASIS:
                gx = np.maximum(0, np.abs(nx[cerca, None] + sx[:, None] * largo - c[..., 0]) - mc[..., 0])
                gz = np.maximum(0, np.abs(nz[cerca, None] + cz_[:, None] * largo - c[..., 1]) - mc[..., 1])
                toca |= (gx * gx + gz * gz < radio * radio).any(1)
            golpe[cerca] = toca
        dano += vivo * golpe * (0.5 + 12 * np.abs(v) / 35)
        nx, nz, nr = np.where(golpe, x, nx), np.where(golpe, z, nz), np.where(golpe, rumbo, nr)
        nv = np.where(golpe, 0, nv)

        a = vivo
        x, z, rumbo, v = np.where(a, nx, x), np.where(a, nz, z), np.where(a, nr, rumbo), np.where(a, nv, v)
        rapido = np.maximum(0, np.abs(v) / top - D.speeding_threshold) / (1 - D.speeding_threshold)
        dano += a * DT * (D.speeding_damage * rapido + D.offroad_damage * ~asfalto * np.minimum(1, np.abs(v) / 20))
        afuera += a * DT * ~asfalto
        sacude += a * np.abs(cambio)
        tiempo += a * DT
        avance = np.where(falta < menos - 0.5, tiempo, avance)
        menos = np.where(a & (falta < menos - 0.5), falta, menos)
        llego = (np.hypot(P[:, 2, 0] - x, P[:, 2, 1] - z) < LLEGADA) & (np.abs(v) < 5)
        vivo = vivo & ~llego & (tiempo < maximo) & (tiempo - avance < PACIENCIA)
        if not vivo.any():
            break
    llego = np.hypot(P[:, 2, 0] - x, P[:, 2, 1] - z) < LLEGADA
    nota = (3 * menos / total + 2 * ~llego + np.where(llego, tiempo, maximo) / refer
            + dano / 12 + 0.5 * afuera / refer + 0.02 * sacude)
    por = lambda a: a.reshape(m, n).mean(1)
    return por(nota), np.stack([por(llego * 1.0), por(np.where(llego, tiempo / refer, np.nan) if llego.all() else tiempo / refer), por(dano), por(afuera)], 1)


def _trabajo(a):
    pesos, semilla, n, dificil = a
    return simular(pesos, rutas(np.random.default_rng(semilla), n, dificil))


def imitar(rng, viajes=500, pasos=2500):
    """Los pesos de una red que copia al profesor. Descenso de gradiente (Adam), escrito a mano."""
    visto = []
    simular(np.zeros((1, N_PESOS)), rutas(rng, viajes, 0.5), visto)
    X = np.concatenate([v[0] for v in visto], 1).T
    Y = np.clip(np.stack([np.concatenate([v[k] for v in visto]) for k in (1, 2)], 1), -0.95, 0.95)
    e, o = ENTRADAS, OCULTAS
    W = [rng.normal(0, 0.5, (o, e)), np.zeros(o), rng.normal(0, 0.3, (2, o)), np.zeros(2)]
    M, V = [np.zeros_like(w) for w in W], [np.zeros_like(w) for w in W]
    for paso in range(1, pasos + 1):
        i = rng.integers(len(X), size=512)
        x, y = X[i], Y[i]
        h = np.tanh(x @ W[0].T + W[1])
        s = np.tanh(h @ W[2].T + W[3])
        ds = (s - y) * (1 - s * s) / len(x)
        dh = ds @ W[2] * (1 - h * h)
        G = [dh.T @ x, dh.sum(0), ds.T @ h, ds.sum(0)]
        for k, g in enumerate(G):
            M[k] = 0.9 * M[k] + 0.1 * g
            V[k] = 0.999 * V[k] + 0.001 * g * g
            W[k] = W[k] - 0.01 * (1 - paso / pasos) * (M[k] / (1 - 0.9 ** paso)) / (np.sqrt(V[k] / (1 - 0.999 ** paso)) + 1e-8)
    s = np.tanh(np.tanh(X @ W[0].T + W[1]) @ W[2].T + W[3])
    print(f"imitación: {len(X):,} momentos, error medio {np.abs(s - Y).mean():.3f}", flush=True)
    return np.concatenate([w.ravel() for w in W])


class CMAES:
    """Estrategia evolutiva con adaptación de la matriz de covarianza (Hansen, 2016)."""

    def __init__(self, inicio, sigma, poblacion, rng):
        n = len(inicio)
        self.n, self.sigma, self.lam, self.rng = n, sigma, poblacion, rng
        self.mu = poblacion // 2
        w = math.log(self.mu + 0.5) - np.log(np.arange(1, self.mu + 1))
        self.w = w / w.sum()
        self.mueff = 1 / (self.w ** 2).sum()
        self.cs = (self.mueff + 2) / (n + self.mueff + 5)
        self.ds = 1 + 2 * max(0, math.sqrt((self.mueff - 1) / (n + 1)) - 1) + self.cs
        self.cc = (4 + self.mueff / n) / (n + 4 + 2 * self.mueff / n)
        self.c1 = 2 / ((n + 1.3) ** 2 + self.mueff)
        self.cmu = min(1 - self.c1, 2 * (self.mueff - 2 + 1 / self.mueff) / ((n + 2) ** 2 + self.mueff))
        self.chi = math.sqrt(n) * (1 - 1 / (4 * n) + 1 / (21 * n * n))
        self.m = np.array(inicio, float)
        self.ps, self.pc = np.zeros(n), np.zeros(n)
        self.C, self.B, self.d = np.eye(n), np.eye(n), np.ones(n)
        self.g = 0

    def pedir(self):
        self.y = self.rng.standard_normal((self.lam, self.n)) * self.d @ self.B.T
        return self.m + self.sigma * self.y

    def decir(self, notas):
        self.g += 1
        y = self.y[np.argsort(notas)[:self.mu]]
        yw = self.w @ y
        self.m = self.m + self.sigma * yw
        self.ps = (1 - self.cs) * self.ps + math.sqrt(self.cs * (2 - self.cs) * self.mueff) * self.B @ ((self.B.T @ yw) / self.d)
        largo = np.linalg.norm(self.ps)
        hs = largo / math.sqrt(1 - (1 - self.cs) ** (2 * self.g)) < (1.4 + 2 / (self.n + 1)) * self.chi
        self.pc = (1 - self.cc) * self.pc + hs * math.sqrt(self.cc * (2 - self.cc) * self.mueff) * yw
        self.C = ((1 - self.c1 - self.cmu) * self.C + self.c1 * np.outer(self.pc, self.pc)
                  + self.cmu * (y.T * self.w) @ y)
        self.sigma *= math.exp(min(1, (self.cs / self.ds) * (largo / self.chi - 1)))
        if self.g % 5 == 0:
            d, self.B = np.linalg.eigh((self.C + self.C.T) / 2)
            self.d = np.sqrt(np.maximum(d, 1e-12))


def main() -> None:
    p = argparse.ArgumentParser(description="Entrena el piloto automático por neuroevolución.")
    p.add_argument("--minutos", type=float, default=6)
    p.add_argument("--semilla", type=int, default=1)
    p.add_argument("--procesos", type=int, default=4)
    p.add_argument("--salida", type=Path, default=PESOS)
    o = p.parse_args()

    rng = np.random.default_rng(o.semilla)
    inicio = time.time()
    es = CMAES(imitar(rng), 0.08, 48, rng)
    mejor, historia = (math.inf, None), []
    with Pool(o.procesos) as pool:
        def calificar(X, semillas, n, dificil):
            """Cada proceso pone las mismas rutas a todas las redes; se promedia."""
            trabajos = [(X, s, n, dificil) for s in semillas]
            notas, res = zip(*pool.map(_trabajo, trabajos))
            return np.mean(notas, 0), np.mean(res, 0)

        while time.time() - inicio < o.minutos * 60:
            dificil = min(1.0, 0.4 + es.g / 100)
            if es.g % 20 == 0:
                # Prueba con rutas fijas, para saber si de verdad mejora y guardar la mejor.
                nota, res = calificar(es.m[None], range(9000, 9000 + o.procesos), 60, 1.0)
                historia.append([es.g, round(float(nota[0]), 3), round(float(res[0, 0]), 3)])
                if nota[0] < mejor[0]:
                    mejor = (float(nota[0]), es.m.copy())
                    o.salida.write_text(json.dumps({
                        "_comment": "Los 306 pesos del piloto automático. Los aprendió ia/entrenar.py; no se editan a mano.",
                        "generacion": es.g, "historia": historia, "pesos": [round(float(w), 5) for w in es.m]}), encoding="utf-8")
                print(f"gen {es.g:4d}  {time.time() - inicio:4.0f} s  nota {nota[0]:.3f}  llega {100 * res[0, 0]:3.0f}%  "
                      f"tiempo {res[0, 1]:.2f}  daño {res[0, 2]:.1f}  afuera {res[0, 3]:.1f} s  sigma {es.sigma:.3f}", flush=True)
            X = es.pedir()
            notas, _ = calificar(X, rng.integers(1 << 30, size=o.procesos), 5, dificil)
            es.decir(notas)
    print(f"mejor nota {mejor[0]:.3f}, {es.g} generaciones, {es.g * 48 * 5 * o.procesos:,} viajes")


if __name__ == "__main__":
    main()
