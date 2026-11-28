"""Titulares de noticias desde feeds RSS."""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from ..utilidades import descargar


@dataclass
class Noticia:
    titulo: str
    resumen: str
    enlace: str
    fecha: datetime | None
    fuente: str


def _limpiar(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(t or ""))).strip()


def parsear_rss(texto: str, fuente: str = "") -> list[Noticia]:
    raiz = ET.fromstring(texto.encode("utf-8") if isinstance(texto, str) else texto)
    noticias = []
    for item in raiz.iter("item"):
        fecha = None
        pub = item.findtext("pubDate")
        if pub:
            try:
                fecha = parsedate_to_datetime(pub)
                if fecha.tzinfo is None:
                    fecha = fecha.replace(tzinfo=timezone.utc)
            except (TypeError, ValueError):
                pass
        noticias.append(Noticia(
            titulo=_limpiar(item.findtext("title", "")),
            resumen=_limpiar(item.findtext("description", ""))[:400],
            enlace=(item.findtext("link") or "").strip(),
            fecha=fecha, fuente=fuente,
        ))
    return noticias


def obtener(feeds: list[str]) -> tuple[list[Noticia], list[str]]:
    todas, errores = [], []
    for url in feeds:
        try:
            dominio = re.sub(r"^https?://(www\.)?([^/]+).*", r"\2", url)
            todas += parsear_rss(descargar(url, ttl_min=15), dominio)
        except Exception as exc:  # noqa: BLE001
            errores.append(f"{url}: {exc}")
    # deduplicar por título
    vistos, unicas = set(), []
    for n in todas:
        k = n.titulo.lower()[:80]
        if k not in vistos:
            vistos.add(k)
            unicas.append(n)
    return unicas, errores
