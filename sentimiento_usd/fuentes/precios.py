"""Precios diarios de DXY, oro y bitcoin (Yahoo Finance; Binance como respaldo para BTC)."""
from __future__ import annotations

import json

import pandas as pd

from ..utilidades import descargar

URL_YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=2y&interval=1d"
URL_BINANCE = "https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1d&limit=730"


def parsear_yahoo(texto: str) -> pd.Series:
    r = json.loads(texto)["chart"]["result"][0]
    cierres = r["indicators"]["quote"][0]["close"]
    idx = pd.to_datetime(r["timestamp"], unit="s").normalize()
    return pd.Series(cierres, index=idx, dtype="float64").dropna()


def parsear_binance(texto: str) -> pd.Series:
    filas = json.loads(texto)
    idx = pd.to_datetime([f[0] for f in filas], unit="ms").normalize()
    return pd.Series([float(f[4]) for f in filas], index=idx)


def obtener(ticker: str) -> pd.Series:
    try:
        return parsear_yahoo(descargar(URL_YAHOO.format(ticker=ticker), ttl_min=15))
    except Exception:
        if ticker.startswith("BTC"):
            return parsear_binance(descargar(URL_BINANCE, ttl_min=15))
        raise
