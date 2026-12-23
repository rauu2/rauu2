"""Datos de demostración (sintéticos) para probar la herramienta sin conexión.

NO son datos reales de mercado: sirven para ver el informe y validar el código.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from .analisis import calendario, youtube as an_youtube
from .analisis.compuesto import DatosEntrada
from .fuentes.noticias import Noticia
from .fuentes.youtube import InfoYouTube, Video
from .modelos import Evento
from .utilidades import parsear_numero


def _ev(ahora, dias, div, titulo, imp, act, fore, prev):
    return Evento(ahora + timedelta(days=dias), div, titulo, imp,
                  parsear_numero(act), parsear_numero(fore), parsear_numero(prev),
                  act or "", fore, prev, "demo")


def _serie(rng, n, inicio, deriva, vol, freq="B", fin=None, positiva=False):
    fin = fin or pd.Timestamp.today().normalize()
    idx = pd.date_range(end=fin, periods=n, freq=freq)
    pasos = rng.normal(deriva, vol, n)
    valores = inicio + np.cumsum(pasos)
    if positiva:
        valores = inicio * np.exp(np.cumsum(rng.normal(deriva, vol, n)))
    return pd.Series(valores, index=idx)


def datos_demo(ahora: datetime | None = None) -> DatosEntrada:
    ahora = ahora or datetime.now(timezone.utc)
    rng = np.random.default_rng(42)
    eventos = [
        _ev(ahora, -6, "USD", "ISM Manufacturing PMI", 3, "49.1", "48.5", "48.7"),
        _ev(ahora, -6, "USD", "JOLTS Job Openings", 2, "7.67M", "7.50M", "7.44M"),
        _ev(ahora, -4, "USD", "ADP Non-Farm Employment Change", 2, "146K", "110K", "103K"),
        _ev(ahora, -4, "USD", "ISM Services PMI", 3, "52.4", "52.0", "51.5"),
        _ev(ahora, -3, "USD", "Unemployment Claims", 2, "213K", "221K", "225K"),
        _ev(ahora, -2, "USD", "Non-Farm Employment Change", 3, "227K", "200K", "36K"),
        _ev(ahora, -2, "USD", "Unemployment Rate", 3, "4.2%", "4.1%", "4.1%"),
        _ev(ahora, -2, "USD", "Average Hourly Earnings m/m", 3, "0.4%", "0.3%", "0.4%"),
        _ev(ahora, -1, "USD", "Prelim UoM Consumer Sentiment", 2, "74.0", "73.0", "71.8"),
        _ev(ahora, -3, "EUR", "Main Refinancing Rate", 3, "3.15%", "3.15%", "3.40%"),
        _ev(ahora, -2, "EUR", "German Flash Manufacturing PMI", 2, "43.2", "43.5", "43.0"),
        _ev(ahora, -1, "GBP", "CPI y/y", 3, "2.6%", "2.5%", "2.3%"),
        _ev(ahora, 1, "USD", "Core CPI m/m", 3, "", "0.3%", "0.3%"),
        _ev(ahora, 1, "USD", "CPI y/y", 3, "", "2.7%", "2.6%"),
        _ev(ahora, 2, "USD", "PPI m/m", 2, "", "0.2%", "0.2%"),
        _ev(ahora, 2, "USD", "Unemployment Claims", 2, "", "220K", "213K"),
        _ev(ahora, 3, "USD", "Retail Sales m/m", 3, "", "0.5%", "0.4%"),
        _ev(ahora, 5, "USD", "Federal Funds Rate", 3, "", "4.25%", "4.50%"),
        _ev(ahora, 4, "EUR", "German ifo Business Climate", 2, "", "85.5", "85.7"),
    ]

    # Historial sintético de sorpresas para que el índice tipo CESI tenga datos
    historial: calendario.Historial = {}
    for ev in eventos:
        if ev.publicado:
            bruta = calendario.sorpresa_bruta(ev) or 0.0
            escala = abs(bruta) if bruta else (abs(ev.prevision or 1) * 0.05)
            serie = historial.setdefault(calendario.clave_historial(ev), {})
            for k in range(1, 9):
                f = (ahora - timedelta(days=30 * k)).isoformat()
                serie[f] = float(rng.normal(0, escala * 1.2))
    calendario.actualizar_historial(historial, eventos)

    n = 1500
    fred = {
        "T10Y2Y": _serie(rng, n, 0.2, 0.0008, 0.03),
        "DGS2": _serie(rng, n, 4.0, 0.0002, 0.04),
        "DFF": pd.Series(4.33, index=pd.date_range(end=pd.Timestamp.today(), periods=n, freq="B")),
        "DFII10": _serie(rng, n, 1.9, 0.0001, 0.03),
        "T10YIE": _serie(rng, n, 2.3, 0.0, 0.015),
        "DTWEXBGS": _serie(rng, n, 120, 0.004, 0.25),
        "ICSA": _serie(rng, 300, 225000, -100, 6000, freq="W-SAT"),
        "WALCL": _serie(rng, 300, 6.8e6, -3000, 8000, freq="W-WED"),
        "UMCSENT": _serie(rng, 80, 70, 0.1, 2.0, freq="MS"),
        "PERMIT": _serie(rng, 80, 1450, 2, 30, freq="MS"),
        "PAYEMS": _serie(rng, 80, 158000, 150, 60, freq="MS"),
        "INDPRO": _serie(rng, 80, 103, 0.02, 0.4, freq="MS"),
        "UNRATE": _serie(rng, 80, 4.0, 0.01, 0.08, freq="MS"),
        "CPILFESL": _serie(rng, 80, 320, 0.8, 0.3, freq="MS"),
    }
    fred["VIXCLS"] = pd.Series(16 * np.exp(np.cumsum(rng.normal(0, 0.04, n)) * 0.3),
                               index=fred["DGS2"].index).clip(10, 45)

    precios = {
        "DXY": _serie(rng, 520, 104.0, 0.0002, 0.004, positiva=True),
        "ORO": _serie(rng, 520, 2300.0, 0.0006, 0.009, positiva=True),
        "BTC": _serie(rng, 520, 60000.0, 0.0008, 0.03, positiva=True, freq="D"),
    }

    titulares = [
        ("Dollar climbs as strong payrolls cool Fed rate cut bets", -3),
        ("Treasury yields rise after hotter-than-expected wage growth", -5),
        ("Fed's Waller: in no hurry to cut rates, policy hawkish for now", -10),
        ("El dólar se fortalece tras el informe de empleo de EE.UU.", -8),
        ("Gold slips as dollar firms, real yields edge higher", -4),
        ("Central banks buying gold at record pace, WGC says", -20),
        ("Bitcoin rallies above key level as ETF inflows return", -6),
        ("Bitcoin falls as liquidations hit leveraged longs", -30),
        ("US consumer sentiment improves, beats expectations", -26),
        ("Inflation cools in services sector, says survey", -40),
    ]
    noticias = [Noticia(t, "", "", ahora + timedelta(hours=h), "demo") for t, h in titulares]

    videos_demo = [
        ("Canal Oro Pro", "suscripcion", -5, 42000, "ORO HOY: rompe resistencia, objetivo nuevos máximos",
         "El oro rompe la resistencia de 2.450. Sigo con compras mientras aguante el soporte. Escenario alcista."),
        ("Gold Daily", "suscripcion", -20, 120000, "XAUUSD analysis: bullish breakout above 2450",
         "Gold is bullish after the breakout. I am buying dips. Support holds at 2420."),
        ("Trader Latino", "descubierto", -30, 8000, "XAU/USD: cuidado, posible corrección",
         "El oro está en sobrecompra. Espero un retroceso hacia 2.380 antes de seguir."),
        ("Crypto Insight", "suscripcion", -8, 90000, "Bitcoin to the moon? ETF inflows return",
         "Bitcoin rally continues, ETF inflows are back. Bullish while above 60k."),
        ("BTC en Español", "descubierto", -50, 15000, "BITCOIN: rompe el soporte, ojo con el desplome",
         "Bitcoin pierde el soporte de 62.000. Escenario bajista a corto plazo, posibles ventas."),
    ]
    videos = [Video(f"demo{i}", f"UCdemo{i}", canal, titulo, desc, ahora + timedelta(hours=h), origen, vistas)
              for i, (canal, origen, h, vistas, titulo, desc) in enumerate(videos_demo)]
    info_yt = InfoYouTube(suscripciones=3, canales_seguidos=5, canales_nuevos=[
        {"canal_id": "UCdemoX", "nombre": "Análisis Oro y BTC (demo)", "apariciones": 4,
         "primera_vez": ahora.isoformat(), "enlace": "https://www.youtube.com/channel/UCdemoX"}])

    return DatosEntrada(eventos=eventos, series_fred=fred, precios=precios,
                        noticias=noticias, historial=historial,
                        lecturas_youtube=an_youtube.leer_videos(videos), info_youtube=info_yt,
                        historial_youtube=[{"fecha": (ahora - timedelta(days=3)).isoformat(), "ORO": -0.2, "BTC": 0.1}],
                        errores=["MODO DEMO: datos sintéticos, no reales"])

