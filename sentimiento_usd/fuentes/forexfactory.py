"""Calendario de ForexFactory.

1) Intenta la página https://www.forexfactory.com/calendar (trae el dato
   'actual' ya publicado, pero suele estar protegida por Cloudflare).
2) Si falla, usa el feed JSON semanal oficial de faireconomy.media (estable,
   trae previsión y anterior; el 'actual' no siempre viene incluido).
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from ..modelos import Evento
from ..utilidades import descargar, parsear_numero

URL_HTML = "https://www.forexfactory.com/calendar?week=this"
URL_HTML_SIGUIENTE = "https://www.forexfactory.com/calendar?week=next"
URL_JSON_SIGUIENTE = "https://nfs.faireconomy.media/ff_calendar_nextweek.json"
URL_JSON = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"

_IMPACTO = {"high": 3, "medium": 2, "low": 1, "holiday": 0, "non-economic": 0}


def _impacto(txt: str) -> int:
    txt = (txt or "").lower()
    for k, v in _IMPACTO.items():
        if k in txt:
            return v
    return 0


def parsear_json(texto: str) -> list[Evento]:
    eventos = []
    for e in json.loads(texto):
        fecha = None
        if e.get("date"):
            try:
                fecha = datetime.fromisoformat(e["date"]).astimezone(timezone.utc)
            except ValueError:
                pass
        act = e.get("actual", "")
        eventos.append(Evento(
            fecha=fecha, divisa=(e.get("country") or "").upper(), titulo=e.get("title", ""),
            impacto=_impacto(e.get("impact", "")),
            actual=parsear_numero(act), prevision=parsear_numero(e.get("forecast")),
            anterior=parsear_numero(e.get("previous")),
            actual_txt=act or "", prevision_txt=e.get("forecast", "") or "",
            anterior_txt=e.get("previous", "") or "", fuente="forexfactory",
        ))
    return eventos


def _extraer_arrays(texto: str, clave: str) -> list[list]:
    """Busca todos los arrays JSON `"clave":[ ... ]` balanceando corchetes."""
    resultados = []
    for m in re.finditer(rf'"{clave}"\s*:\s*\[', texto):
        i = m.end() - 1
        nivel, j, en_cadena, escape = 0, i, False, False
        while j < len(texto):
            c = texto[j]
            if en_cadena:
                if escape:
                    escape = False
                elif c == "\\":
                    escape = True
                elif c == '"':
                    en_cadena = False
            elif c == '"':
                en_cadena = True
            elif c == "[":
                nivel += 1
            elif c == "]":
                nivel -= 1
                if nivel == 0:
                    try:
                        resultados.append(json.loads(texto[i:j + 1]))
                    except json.JSONDecodeError:
                        pass
                    break
            j += 1
    return resultados


def parsear_html(texto: str) -> list[Evento]:
    """La página embebe el estado del calendario como JSON (window.calendarComponentStates)."""
    eventos = []
    for lista in _extraer_arrays(texto, "events"):
        for e in lista:
            if not isinstance(e, dict) or "name" not in e:
                continue
            fecha = None
            if e.get("dateline"):
                fecha = datetime.fromtimestamp(int(e["dateline"]), tz=timezone.utc)
            eventos.append(Evento(
                fecha=fecha, divisa=(e.get("currency") or "").upper(), titulo=e.get("name", ""),
                impacto=_impacto(e.get("impactName") or e.get("impactTitle", "")),
                actual=parsear_numero(e.get("actual")), prevision=parsear_numero(e.get("forecast")),
                anterior=parsear_numero(e.get("revision") or e.get("previous")),
                actual_txt=e.get("actual", "") or "", prevision_txt=e.get("forecast", "") or "",
                anterior_txt=e.get("previous", "") or "", fuente="forexfactory",
            ))
    return eventos


def obtener() -> list[Evento]:
    eventos = _obtener_semana(URL_HTML, URL_JSON)
    # La semana siguiente alimenta la agenda (útil sobre todo en fin de semana)
    try:
        eventos += _obtener_semana(URL_HTML_SIGUIENTE, URL_JSON_SIGUIENTE)
    except RuntimeError:
        pass
    return eventos


def _obtener_semana(url_html: str, url_json: str) -> list[Evento]:
    errores = []
    try:
        eventos = parsear_html(descargar(url_html))
        if eventos:
            return eventos
        errores.append("HTML sin eventos (¿Cloudflare?)")
    except Exception as exc:  # noqa: BLE001
        errores.append(f"HTML: {exc}")
    try:
        return parsear_json(descargar(url_json, ttl_min=60))
    except Exception as exc:  # noqa: BLE001
        errores.append(f"JSON: {exc}")
    raise RuntimeError("ForexFactory no disponible: " + " | ".join(errores))
