"""Calendario económico de Investing.com (es.investing.com/economic-calendar).

Usa el mismo endpoint AJAX que la propia web al filtrar el calendario. Trae
dato actual, previsión, anterior y volatilidad (1-3 toros).
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

from bs4 import BeautifulSoup

from ..modelos import Evento
from ..utilidades import descargar, parsear_numero

URL = "https://es.investing.com/economic-calendar/Service/getCalendarFilteredData"

# IDs de país de Investing: EE.UU., Zona Euro, Japón, Reino Unido, Canadá, Suiza, Suecia
PAISES = [5, 72, 35, 4, 6, 12, 9]
ZONA_HORARIA_UTC = 55


def _formulario(desde: datetime, hasta: datetime) -> list[tuple[str, str]]:
    datos = [("country[]", str(p)) for p in PAISES]
    datos += [("importance[]", str(i)) for i in (1, 2, 3)]
    datos += [
        ("dateFrom", desde.strftime("%Y-%m-%d")),
        ("dateTo", hasta.strftime("%Y-%m-%d")),
        ("timeZone", str(ZONA_HORARIA_UTC)),
        ("timeFilter", "timeOnly"),
        ("currentTab", "custom"),
        ("limit_from", "0"),
    ]
    return datos


def parsear(html: str) -> list[Evento]:
    sopa = BeautifulSoup(html, "html.parser")
    eventos = []
    for fila in sopa.select("tr.js-event-item, tr[id^=eventRowId_]"):
        celda_div = fila.select_one("td.flagCur")
        celda_ev = fila.select_one("td.event")
        if not celda_div or not celda_ev:
            continue
        sent = fila.select_one("td.sentiment")
        impacto = 0
        if sent is not None:
            m = re.search(r"bull(\d)", sent.get("data-img_key", ""))
            impacto = int(m.group(1)) if m else len(sent.select("i.grayFullBullishIcon"))
        fecha = None
        if fila.get("data-event-datetime"):
            try:
                fecha = datetime.strptime(fila["data-event-datetime"], "%Y/%m/%d %H:%M:%S")
                fecha = fecha.replace(tzinfo=timezone.utc)
            except ValueError:
                pass

        def txt(selector: str) -> str:
            c = fila.select_one(selector)
            return c.get_text(strip=True) if c else ""

        act, fore, prev = txt("td.act"), txt("td.fore"), txt("td.prev")
        eventos.append(Evento(
            fecha=fecha, divisa=celda_div.get_text(strip=True).upper()[-3:],
            titulo=celda_ev.get_text(" ", strip=True), impacto=min(impacto, 3),
            actual=parsear_numero(act), prevision=parsear_numero(fore), anterior=parsear_numero(prev),
            actual_txt=act, prevision_txt=fore, anterior_txt=prev, fuente="investing",
        ))
    return eventos


def obtener(dias_atras: int = 7, dias_adelante: int = 7) -> list[Evento]:
    hoy = datetime.now(timezone.utc)
    texto = descargar(
        URL, metodo="POST",
        datos=_formulario(hoy - timedelta(days=dias_atras), hoy + timedelta(days=dias_adelante)),
        cabeceras={
            "X-Requested-With": "XMLHttpRequest",
            "Referer": "https://es.investing.com/economic-calendar/",
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    try:
        html = json.loads(texto)["data"]
    except (json.JSONDecodeError, KeyError) as exc:
        raise RuntimeError("Investing.com devolvió una respuesta inesperada (¿Cloudflare?)") from exc
    return parsear(html)
