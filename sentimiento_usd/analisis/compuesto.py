"""Motor compuesto: combina calendario, macro, noticias y técnico en un sesgo por activo."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

import pandas as pd

from .. import config
from ..fuentes.noticias import Noticia
from ..modelos import Evento, ResultadoComponente, Senal
from ..utilidades import acotar, etiqueta_sesgo
from . import calendario, macro, noticias, tecnico, youtube


@dataclass
class DatosEntrada:
    eventos: list[Evento] = field(default_factory=list)
    series_fred: dict[str, pd.Series] = field(default_factory=dict)
    precios: dict[str, pd.Series] = field(default_factory=dict)
    noticias: list[Noticia] = field(default_factory=list)
    historial: calendario.Historial = field(default_factory=dict)
    lecturas_youtube: list[youtube.LecturaVideo] = field(default_factory=list)
    historial_youtube: list[dict] = field(default_factory=list)
    info_youtube: object | None = None          # fuentes.youtube.InfoYouTube
    errores: list[str] = field(default_factory=list)


@dataclass
class LecturaActivo:
    activo: str
    puntuacion: float
    sesgo: str
    contribuciones: dict[str, float]      # componente -> aporte ponderado
    componentes: dict[str, ResultadoComponente]
    tecnico: tecnico.Tecnico | None = None


@dataclass
class Resultado:
    generado: datetime
    usd: LecturaActivo
    oro: LecturaActivo
    btc: LecturaActivo
    agenda: list[calendario.ItemAgenda]
    por_tipo: dict[str, dict[str, float]]   # fuente -> tipo -> puntuación
    divergencia: str
    indice_sorpresas: float | None
    correlaciones: dict[str, float | None]
    factores: dict[str, Senal | None]
    errores: list[str]
    youtube: dict[str, youtube.DiagnosticoYouTube] = field(default_factory=dict)
    info_youtube: object | None = None


def _combinar(pesos: dict[str, float], valores: dict[str, float | None]) -> tuple[float, dict[str, float]]:
    """Media ponderada que renormaliza si falta algún componente."""
    disponibles = {k: v for k, v in valores.items() if v is not None and k in pesos}
    total = sum(pesos[k] for k in disponibles)
    if total == 0:
        return 0.0, {}
    contrib = {k: pesos[k] / total * v for k, v in disponibles.items()}
    return acotar(sum(contrib.values())), contrib


def _diagnostico_divergencia(por_tipo: dict[str, float]) -> str:
    """Compara indicadores anticipados vs rezagados para detectar posibles giros."""
    ant = por_tipo.get(config.ANTICIPADO)
    rez = por_tipo.get(config.REZAGADO)
    if ant is None or rez is None:
        return "Sin datos suficientes para comparar anticipados y rezagados."
    if ant > 0.15 and rez < -0.15:
        return ("Los ANTICIPADOS mejoran mientras los REZAGADOS siguen débiles: posible giro "
                "ALCISTA del USD en las próximas semanas (lo rezagado suele alcanzar a lo anticipado).")
    if ant < -0.15 and rez > 0.15:
        return ("Los ANTICIPADOS se deterioran mientras los REZAGADOS siguen fuertes: posible giro "
                "BAJISTA del USD (la Fed podría virar a 'dovish'; favorable a oro y BTC).")
    if ant > 0.15 and rez > 0.15:
        return "Anticipados y rezagados alineados al ALZA: tendencia alcista del USD confirmada."
    if ant < -0.15 and rez < -0.15:
        return "Anticipados y rezagados alineados a la BAJA: tendencia bajista del USD confirmada."
    return "Sin divergencia clara entre anticipados y rezagados (mercado en transición)."


def analizar(d: DatosEntrada, ahora: datetime | None = None) -> Resultado:
    ahora = ahora or datetime.now(timezone.utc)
    errores = list(d.errores)

    # --- Calendario ---
    comp_cal, agenda, tipo_cal = calendario.analizar(d.eventos, ahora, d.historial)
    # --- Macro ---
    comp_mac, tipo_mac = macro.analizar(d.series_fred)
    # --- Noticias ---
    comp_not = noticias.analizar(d.noticias, ahora)
    # --- YouTube ---
    comp_yt, diag_yt = youtube.analizar(d.lecturas_youtube, d.historial_youtube, ahora)
    yt = {a: (c.puntuacion if c.senales else None) for a, c in comp_yt.items()}
    # --- Técnico ---
    tec: dict[str, tecnico.Tecnico] = {}
    for activo, serie in d.precios.items():
        try:
            tec[activo] = tecnico.analizar_serie(activo, serie)
        except ValueError as exc:
            errores.append(str(exc))

    # Puntuación combinada por tipo de indicador (calendario 60% / macro 40%)
    por_tipo_comb = {}
    for t in (config.ANTICIPADO, config.COINCIDENTE, config.REZAGADO):
        vals = [(v, w) for v, w in ((tipo_cal.get(t), 0.6), (tipo_mac.get(t), 0.4)) if v is not None]
        if vals:
            por_tipo_comb[t] = sum(v * w for v, w in vals) / sum(w for _, w in vals)

    # --- USD ---
    p_usd, c_usd = _combinar(config.PESOS_USD, {
        "calendario": comp_cal.puntuacion if comp_cal.senales else None,
        "macro": comp_mac.puntuacion if comp_mac.disponible else None,
        "noticias": comp_not["USD"].puntuacion if comp_not["USD"].senales else None,
        "tecnico": tec["DXY"].puntuacion if "DXY" in tec else None,
    })
    usd = LecturaActivo("USD", p_usd, etiqueta_sesgo(p_usd), c_usd,
                        {"calendario": comp_cal, "macro": comp_mac, "noticias": comp_not["USD"],
                         **({"tecnico": tecnico.a_componente(tec["DXY"])} if "DXY" in tec else {})},
                        tec.get("DXY"))

    # --- Factores específicos ---
    f_real = macro.factor_tipos_reales(d.series_fred)
    f_vix = macro.factor_aversion_riesgo(d.series_fred)
    f_liq = macro.factor_liquidez(d.series_fred)

    # --- ORO ---
    p_oro, c_oro = _combinar(config.PESOS_ORO, {
        "usd_inverso": -p_usd,
        "tipos_reales_inverso": -f_real.valor if f_real else None,
        "aversion_riesgo": f_vix.valor if f_vix else None,
        "tecnico": tec["ORO"].puntuacion if "ORO" in tec else None,
        "noticias": comp_not["ORO"].puntuacion if comp_not["ORO"].senales else None,
        "youtube": yt["ORO"],
    })
    oro = LecturaActivo("ORO", p_oro, etiqueta_sesgo(p_oro), c_oro,
                        {"noticias": comp_not["ORO"], "youtube": comp_yt["ORO"],
                         **({"tecnico": tecnico.a_componente(tec["ORO"])} if "ORO" in tec else {})},
                        tec.get("ORO"))

    # --- BTC ---
    p_btc, c_btc = _combinar(config.PESOS_BTC, {
        "usd_inverso": -p_usd,
        "liquidez": f_liq.valor if f_liq else None,
        "apetito_riesgo": -f_vix.valor if f_vix else None,
        "tecnico": tec["BTC"].puntuacion if "BTC" in tec else None,
        "noticias": comp_not["BTC"].puntuacion if comp_not["BTC"].senales else None,
        "youtube": yt["BTC"],
    })
    btc = LecturaActivo("BTC", p_btc, etiqueta_sesgo(p_btc), c_btc,
                        {"noticias": comp_not["BTC"], "youtube": comp_yt["BTC"],
                         **({"tecnico": tecnico.a_componente(tec["BTC"])} if "BTC" in tec else {})},
                        tec.get("BTC"))

    correl = {}
    if "DXY" in d.precios:
        for a in ("ORO", "BTC"):
            if a in d.precios:
                correl[f"{a}-DXY"] = tecnico.correlacion(d.precios[a], d.precios["DXY"])

    return Resultado(
        generado=ahora, usd=usd, oro=oro, btc=btc, agenda=agenda,
        por_tipo={"calendario": tipo_cal, "macro": tipo_mac, "combinado": por_tipo_comb},
        divergencia=_diagnostico_divergencia(por_tipo_comb),
        indice_sorpresas=calendario.indice_sorpresas(d.historial, "USD", ahora),
        correlaciones=correl,
        factores={"tipos_reales": f_real, "aversion_riesgo": f_vix, "liquidez": f_liq},
        errores=errores,
        youtube=diag_yt,
        info_youtube=d.info_youtube,
    )
