"""Descarga HTTP con caché en disco y parseo de cifras económicas."""
from __future__ import annotations

import hashlib
import math
import re
import time
from pathlib import Path

import requests

from . import config

_SUFIJOS = {"k": 1e3, "m": 1e6, "b": 1e9, "t": 1e12}


def descargar(url: str, *, metodo: str = "GET", datos: dict | list | None = None,
              cabeceras: dict | None = None, ttl_min: int | None = None,
              timeout: tuple[float, float] = (6, 15), limite_total: float = 30) -> str:
    """Descarga texto usando caché en disco (evita saturar las webs y bloqueos)."""
    ttl = config.CACHE_TTL_MINUTOS if ttl_min is None else ttl_min
    clave = hashlib.sha1(f"{metodo}{url}{datos!r}".encode()).hexdigest()
    ruta: Path = config.DIRECTORIO_CACHE / f"{clave}.txt"
    if ruta.exists() and (time.time() - ruta.stat().st_mtime) < ttl * 60:
        return ruta.read_text(encoding="utf-8")

    h = {"User-Agent": config.USER_AGENT, "Accept-Language": "es-ES,es;q=0.9,en;q=0.8"}
    h.update(cabeceras or {})
    # stream + límite de tiempo total: evita quedarse colgado con servidores lentos
    inicio = time.monotonic()
    with requests.request(metodo, url, data=datos, headers=h, timeout=timeout, stream=True) as resp:
        resp.raise_for_status()
        trozos = []
        for trozo in resp.iter_content(65536):
            trozos.append(trozo)
            if time.monotonic() - inicio > limite_total:
                raise TimeoutError(f"descarga demasiado lenta: {url}")
        resp._content = b"".join(trozos)
        texto = resp.text
    config.DIRECTORIO_CACHE.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    return texto


def parsear_numero(valor) -> float | None:
    """Convierte '1.2%', '250K', '-0,3%', '1.234,5M', '54.2' en float.

    Admite formato inglés (1,234.5) y español (1.234,5).
    """
    if valor is None:
        return None
    if isinstance(valor, (int, float)):
        return None if (isinstance(valor, float) and math.isnan(valor)) else float(valor)
    s = str(valor).strip().replace("\xa0", "").replace(" ", "")
    if not s or s in {"-", "—"}:
        return None
    m = re.match(r"^([+-]?[\d.,]+)\s*([%kKmMbBtT]?)", s)
    if not m:
        return None
    num, suf = m.group(1), m.group(2).lower()
    if "," in num and "." in num:
        # el último separador es el decimal
        if num.rfind(",") > num.rfind("."):
            num = num.replace(".", "").replace(",", ".")
        else:
            num = num.replace(",", "")
    elif "," in num:
        partes = num.split(",")
        # "1,234" (miles inglés) vs "0,3" (decimal español)
        if len(partes) == 2 and len(partes[1]) == 3 and partes[0].lstrip("+-") not in {"0", ""}:
            num = num.replace(",", "")
        else:
            num = num.replace(",", ".")
    try:
        x = float(num)
    except ValueError:
        return None
    return x * _SUFIJOS.get(suf, 1.0)


def acotar(x: float, lim: float = 1.0) -> float:
    return max(-lim, min(lim, x))


def etiqueta_sesgo(p: float) -> str:
    if p >= config.UMBRAL_SESGO:
        return "ALCISTA"
    if p <= -config.UMBRAL_SESGO:
        return "BAJISTA"
    return "NEUTRAL"
