"""Tendencia de indicadores macro (FRED): anticipados, coincidentes y rezagados."""
from __future__ import annotations

import math

import pandas as pd

from .. import config
from ..config import SerieFred
from ..modelos import ResultadoComponente, Senal
from ..utilidades import acotar


def z_cambio(serie: pd.Series, ventana: int) -> tuple[float, float]:
    """Cambio reciente en `ventana` observaciones y su z-score frente al histórico."""
    s = serie.dropna()
    if len(s) < ventana * 4:
        raise ValueError("serie demasiado corta")
    cambios = s.diff(ventana).dropna()
    actual = float(cambios.iloc[-1])
    std = float(cambios.std()) or 1e-9
    return actual, actual / std


def analizar(series: dict[str, pd.Series]) -> tuple[ResultadoComponente, dict[str, float]]:
    senales = []
    for sf in config.SERIES_FRED:
        s = series.get(sf.codigo)
        if s is None or s.empty:
            continue
        try:
            cambio, z = z_cambio(s, sf.ventana)
        except ValueError:
            continue
        valor = math.tanh(z / 1.5) * sf.direccion_usd
        senales.append(Senal(
            componente="macro",
            descripcion=_describir(sf, s, cambio, valor),
            valor=valor, peso=sf.peso, tipo=sf.tipo,
            extra={"codigo": sf.codigo, "ultimo": float(s.iloc[-1]), "z": z,
                   "fecha": s.index[-1].date().isoformat()},
        ))
    dif = senal_diferencial_2a_ff(series)
    if dif is not None:
        senales.append(dif)
    total = sum(x.peso for x in senales)
    punt = acotar(sum(x.valor * x.peso for x in senales) / total) if total else 0.0
    por_tipo = {}
    for tipo in (config.ANTICIPADO, config.COINCIDENTE, config.REZAGADO):
        sub = [x for x in senales if x.tipo == tipo]
        if sub:
            por_tipo[tipo] = sum(x.valor * x.peso for x in sub) / sum(x.peso for x in sub)
    return (ResultadoComponente("macro", punt, sorted(senales, key=lambda x: -abs(x.valor) * x.peso),
                                disponible=bool(senales)), por_tipo)


def _describir(sf: SerieFred, s: pd.Series, cambio: float, valor: float) -> str:
    verbo = "sube" if cambio > 0 else "baja" if cambio < 0 else "estable"
    efecto = "USD+" if valor > 0.1 else "USD-" if valor < -0.1 else "neutral"
    return (f"{sf.nombre} ({sf.codigo}) {verbo} {cambio:+.2f} en {sf.ventana} obs. "
            f"(último {s.iloc[-1]:.2f}, {s.index[-1]:%Y-%m-%d}) → {efecto}")


# ---------------------------------------------------------------------------
# Factores específicos de oro y bitcoin
# ---------------------------------------------------------------------------
def factor_tipos_reales(series: dict[str, pd.Series]) -> Senal | None:
    """Tipos reales al alza => coste de oportunidad del oro sube => oro bajista."""
    s = series.get(config.SERIE_TIPO_REAL)
    if s is None or len(s) < 100:
        return None
    cambio, z = z_cambio(s, 20)
    return Senal("tipos_reales", f"Tipo real 10a {s.iloc[-1]:.2f}% ({cambio:+.2f} en 20 sesiones)",
                 math.tanh(z / 1.5), tipo="factor")


def factor_aversion_riesgo(series: dict[str, pd.Series]) -> Senal | None:
    """VIX alto o subiendo = miedo. Positivo => más aversión al riesgo."""
    s = series.get(config.SERIE_VIX)
    if s is None or len(s) < 260:
        return None
    ultimo = float(s.iloc[-1])
    percentil = float((s.iloc[-252:] < ultimo).mean())
    _, z = z_cambio(s, 10)
    valor = acotar(0.6 * (percentil - 0.5) * 2 + 0.4 * math.tanh(z / 1.5))
    return Senal("aversion_riesgo",
                 f"VIX {ultimo:.1f} (percentil 1 año {percentil:.0%})", valor, tipo="factor")


def factor_liquidez(series: dict[str, pd.Series]) -> Senal | None:
    """Balance de la Fed creciendo = más liquidez = favorable para activos de riesgo/BTC."""
    s = series.get(config.SERIE_LIQUIDEZ)
    if s is None or len(s) < 60:
        return None
    cambio, z = z_cambio(s, 13)
    pct = cambio / float(s.iloc[-14]) * 100
    return Senal("liquidez", f"Balance Fed {pct:+.1f}% en 13 semanas", math.tanh(z / 1.5),
                 tipo="factor")


def senal_diferencial_2a_ff(series: dict[str, pd.Series]) -> Senal | None:
    """Rendimiento a 2 años menos Fed funds: qué espera el mercado de la Fed.

    >0 => el mercado descuenta subidas (USD+); <0 => descuenta recortes (USD-).
    Se combina el nivel con su cambio reciente (re-pricing de expectativas).
    """
    s2, ff = series.get("DGS2"), series.get(config.SERIE_FED_FUNDS)
    if s2 is None or ff is None or s2.empty or ff.empty:
        return None
    df = pd.concat([s2, ff], axis=1, join="inner").dropna()
    if len(df) < 100:
        return None
    dif = df.iloc[:, 0] - df.iloc[:, 1]
    cambio, z = z_cambio(dif, 20)
    valor = acotar(0.5 * math.tanh(float(dif.iloc[-1]) / 0.75) + 0.5 * math.tanh(z / 1.5))
    lectura = "descuenta subidas" if dif.iloc[-1] > 0.1 else "descuenta recortes" if dif.iloc[-1] < -0.1 else "neutral"
    return Senal("macro", f"Diferencial 2a − Fed funds {dif.iloc[-1]:+.2f} pp ({cambio:+.2f} en 20 sesiones): "
                 f"el mercado {lectura}", valor, config.PESO_DIFERENCIAL_2A_FF, config.ANTICIPADO,
                 extra={"codigo": "DGS2-DFF", "ultimo": float(dif.iloc[-1]), "z": z})
