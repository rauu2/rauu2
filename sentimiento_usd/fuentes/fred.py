"""Series macroeconómicas de la Reserva Federal de St. Louis (FRED).

Usa la descarga CSV pública (no requiere API key).
"""
from __future__ import annotations

import io
from datetime import date, timedelta

import pandas as pd

from ..utilidades import descargar

URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={codigo}&cosd={desde}"


def parsear_csv(texto: str) -> pd.Series:
    df = pd.read_csv(io.StringIO(texto), na_values=["."])
    col_fecha = df.columns[0]
    serie = pd.Series(pd.to_numeric(df.iloc[:, 1], errors="coerce").values,
                      index=pd.to_datetime(df[col_fecha]), name=df.columns[1])
    return serie.dropna()


def obtener(codigo: str, anios: int = 6) -> pd.Series:
    desde = (date.today() - timedelta(days=365 * anios)).isoformat()
    return parsear_csv(descargar(URL.format(codigo=codigo, desde=desde), ttl_min=360))
