"""Series macroeconómicas de la Reserva Federal de St. Louis (FRED).

Usa la descarga CSV pública (no requiere API key).
"""
from __future__ import annotations

import io
import json
import os
from datetime import date, timedelta

import pandas as pd

from ..utilidades import descargar

URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={codigo}&cosd={desde}"
URL_API = ("https://api.stlouisfed.org/fred/series/observations?series_id={codigo}"
           "&api_key={clave}&file_type=json&observation_start={desde}")


def parsear_csv(texto: str) -> pd.Series:
    df = pd.read_csv(io.StringIO(texto), na_values=["."])
    col_fecha = df.columns[0]
    serie = pd.Series(pd.to_numeric(df.iloc[:, 1], errors="coerce").values,
                      index=pd.to_datetime(df[col_fecha]), name=df.columns[1])
    return serie.dropna()


def parsear_api(texto: str) -> pd.Series:
    obs = json.loads(texto)["observations"]
    serie = pd.Series(pd.to_numeric([o["value"] for o in obs], errors="coerce"),
                      index=pd.to_datetime([o["date"] for o in obs]))
    return serie.dropna()


def obtener(codigo: str, anios: int = 6) -> pd.Series:
    """Usa la API oficial si existe la variable FRED_API_KEY (gratis en fred.stlouisfed.org);
    si no, la descarga CSV pública (más lenta desde servidores en la nube)."""
    desde = (date.today() - timedelta(days=365 * anios)).isoformat()
    clave = os.environ.get("FRED_API_KEY", "").strip()
    if clave:
        try:
            return parsear_api(descargar(URL_API.format(codigo=codigo, clave=clave, desde=desde),
                                         ttl_min=360))
        except Exception:  # noqa: BLE001
            pass
    return parsear_csv(descargar(URL.format(codigo=codigo, desde=desde), ttl_min=360,
                                 timeout=(8, 60), limite_total=75))
