"""Detección de spam y estafas en comentarios mediante reglas con puntuación."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

RE_URL = re.compile(r"(https?://|www\.|\b[a-z0-9-]+\.(com|net|org|io|xyz|me|ly|site|top|info|live)\b)", re.I)
RE_TELEFONO = re.compile(r"\+?\d[\d\s().-]{8,}\d")
RE_ARROBA = re.compile(r"@\w{3,}")
RE_EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes y sin caracteres 'decorativos' que usan los spammers para esquivar filtros."""
    t = unicodedata.normalize("NFKD", texto)
    t = "".join(c for c in t if not unicodedata.combining(c))
    return t.lower()


@dataclass
class Veredicto:
    puntos: int
    motivos: list[str]
    accion: str  # 'ninguna' | 'revision' | 'rechazar'


def evaluar(texto: str, autor: str, nombre_canal: str, reglas: dict) -> Veredicto:
    cfg = reglas["moderacion"]
    t = normalizar(texto)
    puntos = 0
    motivos: list[str] = []

    def sumar(p: int, motivo: str) -> None:
        nonlocal puntos
        puntos += p
        motivos.append(f"{motivo} (+{p})")

    for frase in cfg["frases_estafa"]:
        if normalizar(frase) in t:
            sumar(cfg["puntos"]["frase_estafa"], f"frase de estafa «{frase}»")

    for palabra in cfg["palabras_contacto"]:
        if re.search(rf"\b{re.escape(normalizar(palabra))}\b", t):
            sumar(cfg["puntos"]["contacto"], f"pide contacto externo «{palabra}»")
            break

    if RE_URL.search(texto):
        sumar(cfg["puntos"]["enlace"], "contiene enlace")
    if RE_TELEFONO.search(texto):
        sumar(cfg["puntos"]["telefono"], "contiene número de teléfono")
    if RE_ARROBA.search(texto):
        sumar(cfg["puntos"]["usuario_externo"], "menciona usuario externo")
    if len(RE_EMOJI.findall(texto)) >= cfg["max_emojis"]:
        sumar(cfg["puntos"]["muchos_emojis"], "exceso de emojis")

    # Suplantación: el autor usa un nombre casi igual al del canal
    a, c = _solo_letras(autor), _solo_letras(nombre_canal)
    if c and a != c and len(c) >= 4 and (c in a or a in c):
        sumar(cfg["puntos"]["suplantacion"], "nombre del autor imita al canal")

    if puntos >= cfg["umbral_rechazar"]:
        accion = "rechazar"
    elif puntos >= cfg["umbral_revision"]:
        accion = "revision"
    else:
        accion = "ninguna"
    return Veredicto(puntos, motivos, accion)


def _solo_letras(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", normalizar(s))
