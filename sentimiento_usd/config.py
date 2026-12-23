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
# YouTube: vídeos de tus suscripciones y de canales nuevos sobre oro y BTC
# Credenciales (variables de entorno, ver README):
#   YT_API_KEY      clave de la YouTube Data API (búsquedas y suscripciones públicas)
#   YT_CANAL_ID     id de TU canal (UC...), si tus suscripciones son públicas
#   YT_CLIENT_ID / YT_CLIENT_SECRET / YT_REFRESH_TOKEN   alternativa OAuth (suscripciones privadas)
#   ANTHROPIC_API_KEY   opcional: Claude lee la transcripción en vez del léxico
# ---------------------------------------------------------------------------
DIRECTORIO_YOUTUBE = DIRECTORIO_CACHE / "youtube"

# Canales que quieres seguir siempre, aunque no estés suscrito: {"UC...": "Nombre"}
YOUTUBE_CANALES: dict[str, str] = {}

# Búsquedas para descubrir canales nuevos. Cada una gasta 100 unidades de cuota
# (la cuota gratuita es de 10.000 al día), por eso solo se repiten cada YOUTUBE_HORAS_BUSQUEDA.
YOUTUBE_BUSQUEDAS = [
    "XAUUSD análisis",
    "oro trading hoy",
    "gold price forecast",
    "XAUUSD analysis today",
    "bitcoin análisis técnico",
    "bitcoin price prediction",
]
YOUTUBE_HORAS_BUSQUEDA = 6
YOUTUBE_IDIOMAS_TRANSCRIPCION = ["es", "es-419", "es-ES", "es-MX", "en", "en-US", "en-GB"]

# Un canal descubierto pasa a seguirse por RSS cuando ha salido en N vídeos distintos
YOUTUBE_MIN_APARICIONES = 2
YOUTUBE_MAX_CANALES_DESCUBIERTOS = 40
YOUTUBE_MAX_SUSCRIPCIONES = 200

YOUTUBE_DIAS = 7                    # antigüedad máxima de los vídeos analizados
YOUTUBE_VIDA_MEDIA_HORAS = 48       # un vídeo de hace 2 días pesa la mitad
YOUTUBE_MAX_TRANSCRIPCIONES = 30    # transcripciones nuevas por ejecución
YOUTUBE_PESO_ORIGEN = {"suscripcion": 1.0, "fijo": 1.0, "descubierto": 0.6}
YOUTUBE_CONSENSO_EXTREMO = 0.80     # % de vídeos en el mismo sentido que se considera extremo
YOUTUBE_MIN_VIDEOS_CONSENSO = 5

# Análisis con Claude (solo si hay ANTHROPIC_API_KEY). Cada vídeo se analiza una vez y se guarda.
YOUTUBE_MODELO_IA = "claude-opus-5-6"
YOUTUBE_MAX_ANALISIS_IA = 20        # vídeos nuevos analizados con IA por ejecución

# ---------------------------------------------------------------------------
# Pesos del modelo compuesto (suman 1 por activo)
# ---------------------------------------------------------------------------
PESOS_USD = {"calendario": 0.35, "macro": 0.25, "noticias": 0.15, "tecnico": 0.25}

# Oro: inverso al USD, sensible a tipos reales y refugio ante miedo (VIX)
PESOS_ORO = {"usd_inverso": 0.32, "tipos_reales_inverso": 0.18,
             "aversion_riesgo": 0.10, "tecnico": 0.22, "noticias": 0.08, "youtube": 0.10}

# BTC: inverso al USD, muy sensible a liquidez y apetito de riesgo
PESOS_BTC = {"usd_inverso": 0.22, "liquidez": 0.18,
             "apetito_riesgo": 0.14, "tecnico": 0.28, "noticias": 0.08, "youtube": 0.10}

# Vida media (días) del peso de un dato ya publicado en el calendario
VIDA_MEDIA_EVENTO_DIAS = 5
# Vida media (horas) del peso de un titular
VIDA_MEDIA_NOTICIA_HORAS = 24

UMBRAL_SESGO = 0.20   # |puntuación| por encima de esto => alcista/bajista
