"""Configuración central: clasificación de indicadores, pesos y fuentes.

Convención de signos en toda la herramienta:
    +1  => alcista para el USD (dólar fuerte)
    -1  => bajista para el USD (dólar débil)

Para el oro y el bitcoin la relación con el dólar suele ser inversa, por eso
el motor compuesto (analisis/compuesto.py) invierte la señal del USD y le suma
factores propios de cada activo (tipos reales, liquidez, aversión al riesgo).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

DIRECTORIO_CACHE = Path.home() / ".cache" / "sentimiento_usd"
CACHE_TTL_MINUTOS = 30

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
)

# Tipo de indicador
ANTICIPADO = "anticipado"     # leading: se mueve antes que la economía
COINCIDENTE = "coincidente"   # coincident: se mueve con la economía
REZAGADO = "rezagado"         # lagging: confirma lo que ya pasó


@dataclass(frozen=True)
class Indicador:
    nombre: str
    tipo: str
    # +1 si un dato MAYOR de lo esperado es alcista para el USD, -1 si es bajista
    direccion: int
    peso: float
    # Palabras clave (minúsculas) para reconocer el evento en ForexFactory (EN)
    # e Investing.com (ES). Se comprueba que TODAS las de una tupla estén presentes.
    claves: tuple[tuple[str, ...], ...] = field(default_factory=tuple)


# Orden importante: lo más específico primero (p. ej. "core cpi" antes que "cpi").
INDICADORES: list[Indicador] = [
    # --- Política monetaria ---
    Indicador("Decisión de tipos Fed", COINCIDENTE, +1, 3.0,
              (("federal funds rate",), ("fed interest rate",), ("decisión de tipos",),
               ("tipos de interés", "fed"))),
    Indicador("Decisión de tipos (banco central)", COINCIDENTE, +1, 2.5,
              (("interest rate decision",), ("rate decision",), ("policy rate",),
               ("main refinancing rate",), ("official bank rate",), ("cash rate",),
               ("overnight rate",), ("decisión de tipos",), ("tipo de interés",))),
    Indicador("Discurso/Actas FOMC", ANTICIPADO, +1, 1.0,
              (("fomc",), ("fed chair",), ("powell",), ("actas",))),
    # --- Inflación ---
    Indicador("IPC subyacente", REZAGADO, +1, 2.5,
              (("core cpi",), ("ipc subyacente",))),
    Indicador("IPC", REZAGADO, +1, 2.0,
              (("cpi",), ("ipc",))),
    Indicador("PCE subyacente", REZAGADO, +1, 2.5,
              (("core pce",), ("pce subyacente",))),
    Indicador("PCE", REZAGADO, +1, 1.5,
              (("pce",),)),
    Indicador("IPP (precios productor)", ANTICIPADO, +1, 1.2,
              (("ppi",), ("ipp",))),
    Indicador("Ganancias medias por hora", REZAGADO, +1, 1.5,
              (("average hourly earnings",), ("ganancias medias por hora",))),
    # --- Empleo ---
    Indicador("Nóminas ADP", ANTICIPADO, +1, 1.2,
              (("adp",),)),
    Indicador("Nóminas no agrícolas (NFP)", COINCIDENTE, +1, 3.0,
              (("non-farm",), ("nonfarm",), ("nóminas no agrícolas",))),
    Indicador("Tasa de desempleo", REZAGADO, -1, 2.0,
              (("unemployment rate",), ("tasa de desempleo",))),
    Indicador("Peticiones de subsidio", ANTICIPADO, -1, 1.2,
              (("jobless claims",), ("unemployment claims",), ("subsidio por desempleo",))),
    Indicador("Ofertas de empleo JOLTS", ANTICIPADO, +1, 1.3,
              (("jolts",),)),
    # --- Actividad / encuestas (anticipados clásicos) ---
    Indicador("PMI manufacturero ISM", ANTICIPADO, +1, 2.0,
              (("ism manufacturing",), ("pmi manufacturero del ism",), ("ism", "manufactur"))),
    Indicador("PMI servicios ISM", ANTICIPADO, +1, 2.0,
              (("ism services",), ("ism non-manufacturing",), ("ism", "no manufacturero"),
               ("ism", "servicios"))),
    Indicador("PMI S&P Global", ANTICIPADO, +1, 1.0,
              (("pmi",),)),
    Indicador("Fed Filadelfia", ANTICIPADO, +1, 1.0,
              (("philly fed",), ("philadelphia",), ("filadelfia",))),
    Indicador("Empire State", ANTICIPADO, +1, 0.8,
              (("empire state",), ("nueva york",))),
    Indicador("Confianza consumidor Michigan", ANTICIPADO, +1, 1.0,
              (("uom consumer",), ("michigan",))),
    Indicador("Confianza consumidor CB", ANTICIPADO, +1, 1.0,
              (("cb consumer confidence",), ("confianza del consumidor",))),
    Indicador("Permisos de construcción", ANTICIPADO, +1, 0.8,
              (("building permits",), ("permisos de construcción",))),
    Indicador("Pedidos de bienes duraderos", ANTICIPADO, +1, 1.2,
              (("durable goods",), ("bienes duraderos",))),
    # --- Consumo / producción ---
    Indicador("Ventas minoristas", COINCIDENTE, +1, 2.0,
              (("retail sales",), ("ventas minoristas",))),
    Indicador("Producción industrial", COINCIDENTE, +1, 0.8,
              (("industrial production",), ("producción industrial",))),
    Indicador("PIB", REZAGADO, +1, 2.0,
              (("gdp",), ("pib",))),
    Indicador("Ventas de viviendas", COINCIDENTE, +1, 0.6,
              (("home sales",), ("venta de viviendas",), ("ventas de viviendas",))),
]

# Eventos que no aportan señal direccional clara al USD
IGNORAR = ("crude oil", "petróleo", "natural gas", "gas natural", "bond auction",
           "subasta", "bank holiday", "festivo", "baker hughes", "trade balance",
           "balanza comercial", "eia", "api weekly")

# Peso por impacto en el calendario
PESO_IMPACTO = {3: 1.0, 2: 0.55, 1: 0.2, 0: 0.0}

# Divisas del índice DXY y su peso. Un dato fuerte de EUR => DXY baja, etc.
PESOS_DXY = {"EUR": 0.576, "JPY": 0.136, "GBP": 0.119, "CAD": 0.091,
             "SEK": 0.042, "CHF": 0.036}
FACTOR_DIVISAS_EXTRANJERAS = 0.5   # atenuación de eventos no-USD

# ---------------------------------------------------------------------------
# Series macro de FRED (descarga CSV pública, no requiere API key)
# direccion: efecto en el USD de que la serie SUBA.
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SerieFred:
    codigo: str
    nombre: str
    tipo: str
    direccion_usd: int
    peso: float
    # periodos para medir la tendencia (en observaciones de la propia serie)
    ventana: int


SERIES_FRED: list[SerieFred] = [
    SerieFred("T10Y2Y", "Curva 10a-2a", ANTICIPADO, +1, 1.0, 20),
    SerieFred("DGS2", "Rendimiento Tesoro 2a", ANTICIPADO, +1, 1.5, 20),
    SerieFred("DFII10", "Tipo real 10a (TIPS)", ANTICIPADO, +1, 1.5, 20),
    SerieFred("T10YIE", "Inflación esperada 10a", ANTICIPADO, +1, 0.5, 20),
    SerieFred("ICSA", "Peticiones iniciales subsidio", ANTICIPADO, -1, 1.0, 4),
    SerieFred("UMCSENT", "Sentimiento Michigan", ANTICIPADO, +1, 0.5, 3),
    SerieFred("PERMIT", "Permisos construcción", ANTICIPADO, +1, 0.5, 3),
    SerieFred("PAYEMS", "Nóminas no agrícolas", COINCIDENTE, +1, 1.0, 3),
    SerieFred("INDPRO", "Producción industrial", COINCIDENTE, +1, 0.5, 3),
    SerieFred("UNRATE", "Tasa de desempleo", REZAGADO, -1, 1.0, 3),
    SerieFred("CPILFESL", "IPC subyacente", REZAGADO, +1, 1.0, 3),
    SerieFred("DTWEXBGS", "Dólar amplio (Fed)", COINCIDENTE, +1, 1.0, 20),
]

# Diferencial 2 años - Fed funds: el mercado anticipa subidas (>0) o recortes (<0)
SERIE_FED_FUNDS = "DFF"
PESO_DIFERENCIAL_2A_FF = 1.5

# Asimetría documentada (Andersen et al., 2003): las malas noticias pesan más
FACTOR_ASIMETRIA_MALAS = 1.2
# Historial de sorpresas para estandarizarlas (al estilo Citi / ABDV)
ARCHIVO_HISTORIAL = DIRECTORIO_CACHE / "historial_sorpresas.json"
MIN_OBS_HISTORIAL = 6
VENTANA_INDICE_SORPRESAS_DIAS = 90

# Series específicas para oro y BTC (no entran en la puntuación del USD)
SERIE_VIX = "VIXCLS"          # aversión al riesgo
SERIE_LIQUIDEZ = "WALCL"      # balance de la Fed (liquidez)
SERIE_TIPO_REAL = "DFII10"

# ---------------------------------------------------------------------------
# Precios (Yahoo Finance, endpoint de gráficos público)
# ---------------------------------------------------------------------------
TICKERS = {
    "DXY": "DX-Y.NYB",
    "ORO": "GC=F",
    "BTC": "BTC-USD",
}

# ---------------------------------------------------------------------------
# Noticias (RSS)
# ---------------------------------------------------------------------------
FEEDS_NOTICIAS = [
    "https://www.fxstreet.com/rss/news",
    "https://es.investing.com/rss/news_1.rss",      # Forex
    "https://es.investing.com/rss/news_95.rss",     # Indicadores económicos
    "https://news.google.com/rss/search?q=Federal+Reserve+dollar+when:2d&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=gold+price+OR+bitcoin+dollar+when:2d&hl=en-US&gl=US&ceid=US:en",
]

# ---------------------------------------------------------------------------
# Pesos del modelo compuesto (suman 1 por activo)
# ---------------------------------------------------------------------------
PESOS_USD = {"calendario": 0.35, "macro": 0.25, "noticias": 0.15, "tecnico": 0.25}

# Oro: inverso al USD, sensible a tipos reales y refugio ante miedo (VIX)
PESOS_ORO = {"usd_inverso": 0.35, "tipos_reales_inverso": 0.20,
             "aversion_riesgo": 0.10, "tecnico": 0.25, "noticias": 0.10}

# BTC: inverso al USD, muy sensible a liquidez y apetito de riesgo
PESOS_BTC = {"usd_inverso": 0.25, "liquidez": 0.20,
             "apetito_riesgo": 0.15, "tecnico": 0.30, "noticias": 0.10}

# Vida media (días) del peso de un dato ya publicado en el calendario
VIDA_MEDIA_EVENTO_DIAS = 5
# Vida media (horas) del peso de un titular
VIDA_MEDIA_NOTICIA_HORAS = 24

UMBRAL_SESGO = 0.20   # |puntuación| por encima de esto => alcista/bajista
