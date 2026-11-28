"""Análisis del calendario económico: sorpresas vs. consenso y agenda de riesgo."""
from __future__ import annotations

import json
import math
import re
import statistics
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime, timezone

from .. import config
from ..config import Indicador
from ..modelos import Evento, ResultadoComponente, Senal
from ..utilidades import acotar


def clasificar(titulo: str) -> Indicador | None:
    t = titulo.lower()
    if any(x in t for x in config.IGNORAR):
        return None
    for ind in config.INDICADORES:
        for grupo in ind.claves:
            if all(re.search(r"(?<!\w)" + re.escape(k), t) for k in grupo):
                return ind
    return None


# ---------------------------------------------------------------------------
# Historial de sorpresas (para estandarizar como hacen Citi y Andersen et al.)
# ---------------------------------------------------------------------------
Historial = dict[str, dict[str, float]]   # clave_indicador -> {fecha_iso: sorpresa_bruta}


def clave_historial(ev: Evento) -> str:
    ind = clasificar(ev.titulo)
    return f"{ev.divisa}|{ind.nombre if ind else ev.titulo.lower()[:40]}|{_variante(ev.titulo)}"


def cargar_historial(ruta: Path | None = None) -> Historial:
    ruta = ruta or config.ARCHIVO_HISTORIAL
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def guardar_historial(h: Historial, ruta: Path | None = None) -> None:
    ruta = ruta or config.ARCHIVO_HISTORIAL
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(h, ensure_ascii=False, indent=1), encoding="utf-8")


def actualizar_historial(h: Historial, eventos: list[Evento]) -> int:
    nuevos = 0
    for ev in eventos:
        bruta = sorpresa_bruta(ev)
        if bruta is None or ev.fecha is None:
            continue
        serie = h.setdefault(clave_historial(ev), {})
        k = ev.fecha.isoformat()
        if k not in serie:
            nuevos += 1
        serie[k] = bruta
    return nuevos


def sorpresa_bruta(ev: Evento) -> float | None:
    base = ev.prevision if ev.prevision is not None else ev.anterior
    if ev.actual is None or base is None:
        return None
    return ev.actual - base


def sorpresa(ev: Evento, historial: Historial | None = None) -> float | None:
    """Sorpresa normalizada en [-1, 1]: >0 si el dato sale por ENCIMA del consenso.

    Si hay historial suficiente del indicador, se estandariza con la desviación
    típica de sus sorpresas pasadas (z-score). Si no, se usa una escala heurística.
    """
    base = ev.prevision if ev.prevision is not None else ev.anterior
    if ev.actual is None or base is None:
        return None
    if historial:
        previas = list(historial.get(clave_historial(ev), {}).values())
        if len(previas) >= config.MIN_OBS_HISTORIAL:
            std = statistics.pstdev(previas) or 1e-9
            return math.tanh((ev.actual - base) / std / 1.5)
    es_pct = "%" in (ev.actual_txt + ev.prevision_txt + ev.anterior_txt)
    rango = abs(base - ev.anterior) if (ev.prevision is not None and ev.anterior is not None) else 0
    escala = max(rango, abs(base) * 0.03, 0.1 if es_pct else 1e-9)
    return math.tanh((ev.actual - base) / escala)


def expectativa(ev: Evento) -> float | None:
    """Lo que el consenso espera respecto al dato anterior (para eventos pendientes)."""
    if ev.prevision is None or ev.anterior is None:
        return None
    es_pct = "%" in (ev.prevision_txt + ev.anterior_txt)
    escala = max(abs(ev.anterior) * 0.03, 0.1 if es_pct else 1e-9)
    return math.tanh((ev.prevision - ev.anterior) / escala)


def signo_divisa(divisa: str) -> float:
    """Factor con el que un dato de esta divisa afecta al USD (vía DXY)."""
    if divisa == "USD":
        return 1.0
    if divisa in config.PESOS_DXY:
        return -config.PESOS_DXY[divisa] * config.FACTOR_DIVISAS_EXTRANJERAS
    return 0.0


def fusionar(*listas: list[Evento]) -> list[Evento]:
    """Une eventos de varias fuentes, prefiriendo el que ya tiene dato publicado."""
    por_clave: dict[tuple, Evento] = {}
    for lista in listas:
        for ev in lista:
            ind = clasificar(ev.titulo)
            dia = ev.fecha.date().isoformat() if ev.fecha else ""
            k = (dia, ev.divisa, ind.nombre if ind else ev.titulo.lower()[:25],
                 # distinguir subyacente/general, m/m vs a/a dentro del mismo indicador
                 _variante(ev.titulo))
            previo = por_clave.get(k)
            if previo is None or (not previo.publicado and ev.publicado):
                por_clave[k] = ev
    return sorted(por_clave.values(), key=lambda e: e.fecha or datetime.max.replace(tzinfo=timezone.utc))


def _variante(titulo: str) -> str:
    t = titulo.lower()
    if re.search(r"y/y|a/a|anual|yoy", t):
        return "a"
    if re.search(r"m/m|mensual|mom", t):
        return "m"
    if re.search(r"q/q|t/t|trimestral", t):
        return "q"
    return ""


@dataclass
class ItemAgenda:
    evento: Evento
    indicador: Indicador | None
    expectativa: float | None
    relevancia: float


def analizar(eventos: list[Evento], ahora: datetime | None = None,
             historial: Historial | None = None
             ) -> tuple[ResultadoComponente, list[ItemAgenda], dict[str, float]]:
    """Devuelve (componente calendario, agenda próxima, puntuación por tipo de indicador)."""
    ahora = ahora or datetime.now(timezone.utc)
    senales: list[Senal] = []
    agenda: list[ItemAgenda] = []

    for ev in eventos:
        factor_div = signo_divisa(ev.divisa)
        if factor_div == 0 or ev.impacto == 0:
            continue
        ind = clasificar(ev.titulo)
        if ind is None and ev.impacto < 3:
            continue
        direccion = ind.direccion if ind else 1
        peso_ind = ind.peso if ind else 0.8
        relevancia = peso_ind * config.PESO_IMPACTO.get(ev.impacto, 0) * abs(factor_div)

        if not ev.publicado:
            if ev.fecha is None or ev.fecha >= ahora:
                agenda.append(ItemAgenda(ev, ind, expectativa(ev), relevancia))
            continue

        s = sorpresa(ev, historial)
        if s is None:
            continue
        dias = max(0.0, (ahora - ev.fecha).total_seconds() / 86400) if ev.fecha else 3
        decaimiento = 0.5 ** (dias / config.VIDA_MEDIA_EVENTO_DIAS)
        valor = s * direccion * math.copysign(1, factor_div)
        peso_final = relevancia * decaimiento
        if ev.divisa == "USD" and valor < 0:
            peso_final *= config.FACTOR_ASIMETRIA_MALAS   # las malas noticias pesan más
        lado = "por encima de" if s > 0 else "por debajo de" if s < 0 else "en línea con"
        efecto = "USD+" if valor > 0 else "USD-" if valor < 0 else "neutral"
        senales.append(Senal(
            componente="calendario",
            descripcion=(f"[{ev.divisa}] {ev.titulo}: {ev.actual_txt or ev.actual} "
                         f"{lado} la previsión {ev.prevision_txt or ev.anterior_txt} → {efecto}"),
            valor=valor, peso=peso_final,
            tipo=ind.tipo if ind else "",
            extra={"fecha": ev.fecha.isoformat() if ev.fecha else None, "sorpresa": s},
        ))

    puntuacion = _media_ponderada(senales)
    por_tipo = {}
    for tipo in (config.ANTICIPADO, config.COINCIDENTE, config.REZAGADO):
        sub = [s for s in senales if s.tipo == tipo]
        if sub:
            por_tipo[tipo] = _media_ponderada(sub)

    agenda.sort(key=lambda a: (a.evento.fecha or ahora, -a.relevancia))
    comp = ResultadoComponente("calendario", puntuacion,
                               sorted(senales, key=lambda s: -s.peso * abs(s.valor)),
                               disponible=bool(senales) or bool(agenda))
    return comp, agenda, por_tipo


def _media_ponderada(senales: list[Senal]) -> float:
    total = sum(s.peso for s in senales)
    if total <= 0:
        return 0.0
    media = sum(s.valor * s.peso for s in senales) / total
    # Con poca evidencia se encoge hacia 0 (evita sesgos fuertes por un único dato menor)
    confianza = 1 - math.exp(-total / 2.0)
    return acotar(media * confianza)


def indice_sorpresas(historial: Historial, divisa: str = "USD",
                     ahora: datetime | None = None) -> float | None:
    """Índice de sorpresas económicas al estilo Citi (CESI), en [-100, 100].

    Media ponderada de sorpresas estandarizadas de los últimos 90 días, con
    decaimiento exponencial y el peso de cada indicador.
    """
    ahora = ahora or datetime.now(timezone.utc)
    num = den = 0.0
    for clave, serie in historial.items():
        div, nombre, _ = (clave.split("|") + ["", ""])[:3]
        if div != divisa or len(serie) < 2:
            continue
        ind = next((i for i in config.INDICADORES if i.nombre == nombre), None)
        if ind is None:
            continue
        std = statistics.pstdev(serie.values()) or 1e-9
        for fecha_iso, bruta in serie.items():
            fecha = datetime.fromisoformat(fecha_iso)
            dias = (ahora - fecha).total_seconds() / 86400
            if dias < 0 or dias > config.VENTANA_INDICE_SORPRESAS_DIAS:
                continue
            w = ind.peso * 0.5 ** (dias / 30)
            num += math.tanh(bruta / std / 1.5) * ind.direccion * w
            den += w
    if den == 0:
        return None
    return round(100 * num / den, 1)
