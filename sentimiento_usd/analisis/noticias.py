"""Sentimiento de titulares (inglés y español) mediante léxico financiero.

Es un enfoque transparente y sin dependencias: cada titular suma o resta según
frases típicas (hawkish/dovish, "el dólar sube/cae", etc.). Más adelante se
puede sustituir por un modelo de lenguaje sin cambiar el resto del sistema.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone

from .. import config
from ..fuentes.noticias import Noticia
from ..modelos import ResultadoComponente, Senal
from ..utilidades import acotar

_DOLAR = r"(?:dollar|greenback|usd|dxy|dólar|billete verde)"
_SUBE = r"(?:rises?|gains?|climbs?|jumps?|rall(?:y|ies)|strengthens?|firms?|surges?|advances?|soars?|extends gains|sube|gana|avanza|se fortalece|repunta|se dispara)"
_BAJA = r"(?:falls?|drops?|slips?|slides?|weakens?|declines?|tumbles?|sinks?|retreats?|eases?|loses?|plunges?|cae|baja|retrocede|se debilita|pierde|se hunde)"

# (patrón, peso) — peso positivo = USD alcista
LEXICO_USD: list[tuple[str, float]] = [
    (rf"{_DOLAR}\W+(?:\w+\W+){{0,2}}{_SUBE}", 1.0),
    (rf"{_DOLAR}\W+(?:\w+\W+){{0,2}}{_BAJA}", -1.0),
    (r"hawkish|halc[oó]n|agresiv[oa]s? (?:la )?fed", 0.9),
    (r"dovish|paloma|moderad[oa] (?:la )?fed", -0.9),
    (r"rate hike|hike rates|raises? rates|subida de tipos|alza de tipos|sube (?:los )?tipos", 0.8),
    (r"rate cuts?|cuts? rates|lower rates|recorte de tipos|rebaja de tipos|baja (?:los )?tipos|bajada de tipos", -0.8),
    (r"higher for longer|hold rates|pause|mantiene (?:los )?tipos", 0.4),
    (r"(?:yields?|treasur(?:y|ies)|rendimientos?)\W+(?:\w+\W+){0,2}" + _SUBE, 0.6),
    (r"(?:yields?|treasur(?:y|ies)|rendimientos?)\W+(?:\w+\W+){0,2}" + _BAJA, -0.6),
    (r"(?:hot|sticky|accelerat\w*|hotter)[- ](?:than[- ]expected )?inflation|inflation (?:accelerates|heats up|rises)|inflaci[oó]n (?:persistente|se acelera|repunta|sube)", 0.7),
    (r"inflation (?:cools|eases|slows|falls)|cooling inflation|inflaci[oó]n (?:se modera|baja|cede|se enfr[ií]a)", -0.7),
    (r"strong (?:jobs|payrolls|data|economy)|robust|beats? (?:expectations|estimates|forecasts)|better[- ]than[- ]expected|mejor de lo esperado|supera (?:las )?(?:previsiones|expectativas)|s[oó]lid[oa]", 0.6),
    (r"weak (?:jobs|payrolls|data|economy)|miss(?:es)? (?:expectations|estimates)|worse[- ]than[- ]expected|peor de lo esperado|decepciona|layoffs|despidos", -0.6),
    (r"recession|slowdown|recesi[oó]n|desaceleraci[oó]n|contracci[oó]n", -0.5),
    (r"safe[- ]haven demand for (?:the )?(?:dollar|usd)|refugio en el d[oó]lar", 0.5),
    (r"government shutdown|cierre del gobierno|debt ceiling|techo de deuda|downgrade|rebaja (?:de )?(?:la )?calificaci[oó]n", -0.5),
]

# Para filtrar titulares relacionados con EE.UU./USD
CONTEXTO_USD = re.compile(
    r"\b(?:fed|fomc|powell|dollar|greenback|usd|dxy|treasur|u\.s\.|us|united states|"
    r"wall street|nfp|payrolls|cpi|pce|ism|jobless|d[oó]lar|ee\.\s?uu\.|estados unidos|"
    r"reserva federal|n[oó]minas|ipc)\b", re.I)

_ORO = r"(?:gold|xau|oro|bullion)"
LEXICO_ORO: list[tuple[str, float]] = [
    (rf"{_ORO}\W+(?:\w+\W+){{0,2}}{_SUBE}", 1.0),
    (rf"{_ORO}\W+(?:\w+\W+){{0,2}}{_BAJA}", -1.0),
    (rf"{_ORO}.*(?:record|all-time high|m[aá]ximos? hist[oó]ric)", 0.8),
    (r"central banks? (?:buy|buying|purchases?)|compras? de (?:oro por )?bancos centrales", 0.6),
    (rf"{_ORO}.*(?:outflows|salidas)", -0.5),
]

_BTC = r"(?:bitcoin|btc|crypto|cripto\w*)"
LEXICO_BTC: list[tuple[str, float]] = [
    (rf"{_BTC}\W+(?:\w+\W+){{0,2}}{_SUBE}", 1.0),
    (rf"{_BTC}\W+(?:\w+\W+){{0,2}}{_BAJA}", -1.0),
    (rf"{_BTC}.*(?:record|all-time high|m[aá]ximos? hist[oó]ric)", 0.8),
    (r"etf (?:inflows|entradas)|entradas (?:en|a) (?:los )?etf", 0.7),
    (r"etf (?:outflows|salidas)|salidas de (?:los )?etf", -0.7),
    (r"hack|exploit|sec (?:sues|lawsuit)|liquidations|liquidaciones|demanda de la sec", -0.6),
    (r"adoption|approval|aprobaci[oó]n|adopci[oó]n|strategic reserve|reserva estrat[eé]gica", 0.5),
]


# "Canadian dollar", "dólar australiano", "Aussie"... no son el USD
OTROS_DOLARES = re.compile(
    r"(?:canadian|australian|aussie|new zealand|nz|kiwi|singapore|hong kong|taiwan|loonie)\s+dollars?"
    r"|d[oó]lar(?:es)?\s+(?:canadiense|australiano|neozeland[eé]s|de singapur|de hong kong)s?"
    r"|\b(?:aud|cad|nzd|sgd|hkd)/?usd|usd/?(?:cad|sgd|hkd)", re.I)


def puntuar(texto: str, lexico: list[tuple[str, float]], quitar_otros_dolares: bool = False
            ) -> tuple[float, list[str]]:
    t = texto.lower()
    if quitar_otros_dolares:
        t = OTROS_DOLARES.sub(" otra divisa ", t)
    total, coincidencias = 0.0, []
    for patron, peso in lexico:
        if re.search(patron, t):
            total += peso
            coincidencias.append(patron.split("|")[0][:30])
    return acotar(math.tanh(total)), coincidencias


def _analizar(noticias: list[Noticia], lexico, nombre: str, filtro=None,
              ahora: datetime | None = None) -> ResultadoComponente:
    ahora = ahora or datetime.now(timezone.utc)
    senales = []
    for n in noticias:
        texto = f"{n.titulo}. {n.resumen}"
        if filtro is not None and not filtro.search(texto):
            continue
        # el titular pesa el doble que el resumen
        quitar = lexico is LEXICO_USD
        if quitar and not CONTEXTO_USD.search(OTROS_DOLARES.sub(" ", texto)):
            continue
        v_tit, _ = puntuar(n.titulo, lexico, quitar)
        v_res, _ = puntuar(n.resumen, lexico, quitar)
        valor = acotar((2 * v_tit + v_res) / 3 if n.resumen else v_tit)
        if abs(valor) < 0.05:
            continue
        horas = max(0.0, (ahora - n.fecha).total_seconds() / 3600) if n.fecha else 24
        if horas > 24 * 7:
            continue
        peso = 0.5 ** (horas / config.VIDA_MEDIA_NOTICIA_HORAS)
        senales.append(Senal(nombre, n.titulo, valor, peso,
                             extra={"enlace": n.enlace, "fuente": n.fuente,
                                    "fecha": n.fecha.isoformat() if n.fecha else None}))
    total = sum(s.peso for s in senales)
    punt = 0.0
    if total:
        punt = sum(s.valor * s.peso for s in senales) / total
        punt *= 1 - math.exp(-total / 1.5)   # poca evidencia => más cerca de 0
    return ResultadoComponente(nombre, acotar(punt),
                               sorted(senales, key=lambda s: -s.peso * abs(s.valor)),
                               disponible=bool(noticias))


def analizar(noticias: list[Noticia], ahora: datetime | None = None) -> dict[str, ResultadoComponente]:
    return {
        "USD": _analizar(noticias, LEXICO_USD, "noticias", CONTEXTO_USD, ahora),
        "ORO": _analizar(noticias, LEXICO_ORO, "noticias_oro", re.compile(_ORO, re.I), ahora),
        "BTC": _analizar(noticias, LEXICO_BTC, "noticias_btc", re.compile(_BTC, re.I), ahora),
    }
