"""Análisis técnico simple: tendencia por medias, momentum y RSI."""
from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd

from ..modelos import ResultadoComponente, Senal


@dataclass
class Tecnico:
    activo: str
    precio: float
    sma20: float
    sma50: float
    sma200: float
    rsi14: float
    retorno20: float
    puntuacion: float


def rsi(s: pd.Series, n: int = 14) -> float:
    d = s.diff()
    sube = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    baja = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = sube.iloc[-1] / baja.iloc[-1] if baja.iloc[-1] else float("inf")
    return float(100 - 100 / (1 + rs))


def analizar_serie(activo: str, s: pd.Series) -> Tecnico:
    s = s.dropna()
    if len(s) < 210:
        raise ValueError(f"histórico insuficiente para {activo}")
    p = float(s.iloc[-1])
    sma20, sma50, sma200 = (float(s.rolling(n).mean().iloc[-1]) for n in (20, 50, 200))
    ret = s.pct_change().dropna()
    vol = float(ret.iloc[-60:].std()) or 1e-9
    ret20 = p / float(s.iloc[-21]) - 1
    tendencia = (0.25 * (1 if p > sma20 else -1) + 0.35 * (1 if p > sma50 else -1)
                 + 0.40 * (1 if sma50 > sma200 else -1))
    momentum = math.tanh(ret20 / (vol * math.sqrt(20)))
    return Tecnico(activo, p, sma20, sma50, sma200, rsi(s), ret20,
                   0.6 * tendencia + 0.4 * momentum)


def a_componente(t: Tecnico) -> ResultadoComponente:
    senales = [
        Senal("tecnico", f"{t.activo} {t.precio:,.2f} vs SMA50 {t.sma50:,.2f} / SMA200 {t.sma200:,.2f}",
              1.0 if t.precio > t.sma50 else -1.0, 0.35),
        Senal("tecnico", f"Cruce SMA50/SMA200: {'dorado (alcista)' if t.sma50 > t.sma200 else 'de la muerte (bajista)'}",
              1.0 if t.sma50 > t.sma200 else -1.0, 0.40),
        Senal("tecnico", f"Momentum 20 sesiones {t.retorno20:+.1%}", math.copysign(1, t.retorno20), 0.25),
    ]
    if t.rsi14 > 70:
        senales.append(Senal("tecnico", f"RSI14 {t.rsi14:.0f}: sobrecompra (riesgo de corrección)", -0.3, 0.1))
    elif t.rsi14 < 30:
        senales.append(Senal("tecnico", f"RSI14 {t.rsi14:.0f}: sobreventa (posible rebote)", 0.3, 0.1))
    else:
        senales.append(Senal("tecnico", f"RSI14 {t.rsi14:.0f}", 0.0, 0.0))
    return ResultadoComponente(f"tecnico_{t.activo}", t.puntuacion, senales)


def correlacion(a: pd.Series, b: pd.Series, n: int = 60) -> float | None:
    df = pd.concat([a, b], axis=1, join="inner").pct_change().dropna().iloc[-n:]
    if len(df) < n // 2:
        return None
    return float(df.iloc[:, 0].corr(df.iloc[:, 1]))
