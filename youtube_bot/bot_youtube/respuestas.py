"""Elección de respuesta automática según palabras clave."""
from __future__ import annotations

import random
import re

from .moderacion import normalizar


def elegir_respuesta(texto: str, autor: str, reglas: dict, azar: random.Random | None = None) -> str | None:
    """Devuelve el texto a responder o None si ninguna regla aplica."""
    azar = azar or random.Random()
    cfg = reglas["respuestas"]
    t = normalizar(texto)
    if len(t.strip()) < cfg.get("longitud_minima", 0):
        return None

    for regla in cfg["reglas"]:
        if any(re.search(rf"\b{re.escape(normalizar(p))}", t) for p in regla["palabras"]):
            return _rellenar(azar.choice(regla["respuestas"]), autor)

    por_defecto = cfg.get("por_defecto") or []
    if por_defecto:
        return _rellenar(azar.choice(por_defecto), autor)
    return None


def _rellenar(plantilla: str, autor: str) -> str:
    nombre = autor.lstrip("@").strip() or "amigo/a"
    return plantilla.replace("{autor}", nombre)
