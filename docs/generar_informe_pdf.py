"""Genera docs/informe_metodologias.pdf (informe de la investigación).

Uso: python docs/generar_informe_pdf.py
"""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.fonts import addMapping
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

SALIDA = Path(__file__).with_name("informe_metodologias.pdf")

# --- Fuentes tipográficas (DejaVu cubre acentos, flechas y símbolos) ---
FUENTE, FUENTE_B = "Helvetica", "Helvetica-Bold"
for base in (Path("/usr/share/fonts/truetype/dejavu"), Path("C:/Windows/Fonts")):
    r, b = base / "DejaVuSans.ttf", base / "DejaVuSans-Bold.ttf"
    if r.exists() and b.exists():
        pdfmetrics.registerFont(TTFont("DV", str(r)))
        pdfmetrics.registerFont(TTFont("DV-B", str(b)))
        FUENTE, FUENTE_B = "DV", "DV-B"
        # para que <b> funcione dentro de los párrafos
        addMapping("DV", 0, 0, "DV"); addMapping("DV", 1, 0, "DV-B")
        addMapping("DV", 0, 1, "DV"); addMapping("DV", 1, 1, "DV-B")
        break

AZUL = colors.HexColor("#1d3557")
ACENTO = colors.HexColor("#b7791f")
GRIS = colors.HexColor("#5f6b7a")
LINEA = colors.HexColor("#d9dee5")
FONDO = colors.HexColor("#f3f5f8")

ss = getSampleStyleSheet()
E = {
    "titulo": ParagraphStyle("t", fontName=FUENTE_B, fontSize=22, leading=27, textColor=AZUL, spaceAfter=6),
    "subt": ParagraphStyle("st", fontName=FUENTE, fontSize=11.5, leading=16, textColor=GRIS, spaceAfter=18),
    "h1": ParagraphStyle("h1", fontName=FUENTE_B, fontSize=15, leading=19, textColor=AZUL,
                         spaceBefore=16, spaceAfter=8, keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName=FUENTE_B, fontSize=11.5, leading=15, textColor=AZUL,
                         spaceBefore=10, spaceAfter=4, keepWithNext=1),
    "p": ParagraphStyle("p", fontName=FUENTE, fontSize=9.6, leading=14, spaceAfter=6, alignment=TA_LEFT),
    "li": ParagraphStyle("li", fontName=FUENTE, fontSize=9.6, leading=13.5, leftIndent=12,
                         bulletIndent=2, spaceAfter=3),
    "nota": ParagraphStyle("n", fontName=FUENTE, fontSize=8.4, leading=11.5, textColor=GRIS, spaceAfter=4),
    "celda": ParagraphStyle("c", fontName=FUENTE, fontSize=8.2, leading=10.8),
    "celda_b": ParagraphStyle("cb", fontName=FUENTE_B, fontSize=8.2, leading=10.8, textColor=colors.white),
    "caja": ParagraphStyle("k", fontName=FUENTE, fontSize=9.4, leading=13.5),
    "codigo": ParagraphStyle("code", fontName="Courier", fontSize=8.4, leading=11.5,
                             backColor=FONDO, borderPadding=6, spaceBefore=4, spaceAfter=8),
}


def P(t, e="p"):
    return Paragraph(t, E[e])


def lista(items):
    return [Paragraph(i, E["li"], bulletText="•") for i in items]


def caja(texto, color=ACENTO):
    t = Table([[Paragraph(texto, E["caja"])]], colWidths=[17 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), FONDO),
        ("LINEBEFORE", (0, 0), (0, -1), 3, color),
        ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return KeepTogether([t, Spacer(1, 8)])


def tabla(filas, anchos):
    datos = [[Paragraph(str(c), E["celda_b"]) for c in filas[0]]]
    datos += [[Paragraph(str(c), E["celda"]) for c in f] for f in filas[1:]]
    t = Table(datos, colWidths=[a * cm for a in anchos], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), AZUL),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, FONDO]),
        ("GRID", (0, 0), (-1, -1), 0.4, LINEA),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return KeepTogether([t, Spacer(1, 10)])


def pie(canvas, doc):
    canvas.saveState()
    canvas.setFont(FUENTE, 7.5)
    canvas.setFillColor(GRIS)
    canvas.drawString(2 * cm, 1.2 * cm, "Metodologías para anticipar la tendencia del USD · Oro y Bitcoin")
    canvas.drawRightString(19 * cm, 1.2 * cm, f"Página {doc.page}")
    canvas.setStrokeColor(LINEA)
    canvas.line(2 * cm, 1.5 * cm, 19 * cm, 1.5 * cm)
    canvas.restoreState()


def contenido():
    h = []
    h += [P("Metodologías para anticipar la tendencia del dólar a partir de datos macro y noticias", "titulo"),
          P("Informe de investigación y diseño del escáner de sentimiento · Aplicación a oro (XAU/USD) y "
            "bitcoin (BTC/USD) · Noviembre de 2026", "subt")]

    # 1. Resumen
    h += [P("1. Resumen ejecutivo", "h1")]
    h += lista([
        "<b>Lo que mueve al dólar no es el dato, sino la sorpresa frente al consenso.</b> La evidencia académica "
        "(Andersen, Bollerslev, Diebold y Vega, 2003) muestra que el tipo de cambio salta de inmediato cuando un "
        "dato se desvía de lo esperado, que los datos más puntuales pesan más y que las malas noticias pesan más "
        "que las buenas.",
        "<b>Las sorpresas deben estandarizarse y agregarse</b> en un índice que se va actualizando, al estilo del "
        "Citi Economic Surprise Index: cada sorpresa se divide por la desviación típica histórica de las sorpresas de ese indicador, "
        "se pondera por su importancia y se descuenta con el tiempo.",
        "<b>La tendencia se adelanta comparando indicadores anticipados con rezagados.</b> Cuando los anticipados "
        "(PMI/ISM, peticiones de subsidio, permisos, confianza, curva de tipos) giran antes que los rezagados (IPC, "
        "paro, PIB), suele anticipar un cambio de narrativa de la Fed y, con él, del dólar.",
        "<b>El canal que más directamente lleva lo macro al dólar es el de las expectativas de tipos</b>: el rendimiento a 2 años, su "
        "diferencial frente a los Fed funds y los futuros de Fed funds.",
        "<b>El sentimiento de noticias aporta información, pero no basta por sí solo.</b> Distinguir un tono "
        "'hawkish' de uno 'dovish' es una tarea distinta de medir si una noticia es positiva o negativa, y los clasificadores "
        "especializados superan a las reglas por léxico.",
        "<b>Para el oro</b>, el modelo GRAM del World Gold Council agrupa los factores en cuatro bloques: expansión "
        "económica, riesgo e incertidumbre, coste de oportunidad (tipos reales y dólar) y momentum. <b>Para el "
        "bitcoin</b> la evidencia es mixta: no reacciona de forma sistemática a todo el calendario, pero las "
        "sorpresas de IPC y la liquidez han ganado peso recientemente.",
        "Con estas conclusiones se ha construido la versión 1 del escáner, que combina cuatro bloques "
        "(calendario, macro, noticias y técnico) en una puntuación de −1 a +1 para USD, oro y BTC, explicando "
        "cada aporte.",
    ])

    # 2. Marco
    h += [P("2. Marco conceptual: cómo la información macro llega al precio", "h1"),
          P("El mercado de divisas descuenta las expectativas de forma continua. Por eso un dato publicado mueve el "
            "precio solo en la medida en que <b>cambia las expectativas</b> sobre crecimiento, inflación y, sobre todo, "
            "sobre la trayectoria de los tipos de la Reserva Federal. La cadena causal que usamos es:"),
          caja("<b>Dato o noticia</b> → <b>sorpresa frente al consenso</b> → <b>revisión de expectativas de la Fed</b> "
               "(rendimiento a 2 años, futuros de Fed funds) → <b>dólar (DXY)</b> → <b>oro y bitcoin</b> (relación "
               "habitualmente inversa con el dólar, modulada por los tipos reales, la liquidez y el apetito por el riesgo)."),
          P("Hallazgos clave de Andersen, Bollerslev, Diebold y Vega (AER, 2003), estudio de referencia con cotizaciones "
            "en tiempo real del USD frente a las principales divisas:", "p")]
    h += lista([
        "Las sorpresas producen <b>saltos inmediatos</b> en la media condicional del tipo de cambio, con poco "
        "movimiento posterior. El ajuste es rápido, así que la ventaja no está en reaccionar al dato, sino en "
        "<b>prepararse antes</b> y en leer la <b>acumulación</b> de sorpresas.",
        "<b>Los datos más puntuales influyen más</b>: los que se publican antes en el ciclo, como el ISM, las nóminas o las "
        "peticiones de subsidio, mueven más que los que llegan tarde.",
        "<b>Asimetría</b>: las malas noticias tienen más impacto que las buenas.",
        "La volatilidad se ajusta más despacio que el precio.",
    ])

    # 3. Metodologías
    h += [P("3. Metodologías evaluadas", "h1")]

    h += [P("3.1 Sorpresas estandarizadas e índices de sorpresas (estilo Citi)", "h2"),
          P("Según la descripción recogida por Bloomberg, el Citi Economic Surprise Index (CESI) se define como la suma "
            "ponderada de las desviaciones típicas históricas de las sorpresas (dato real frente a la mediana de la "
            "encuesta), calculada a diario sobre una ventana móvil de tres meses. Una lectura positiva indica que los datos "
            "superan al consenso. Un trabajo de la Universidad Erasmus que contrastó el índice con el mercado de divisas "
            "(2003-2012) concluye que las sorpresas influyen sobre todo en la <b>dirección</b> del tipo de cambio, y que "
            "índices sencillos de actividad real funcionan casi tan bien como los más complejos."),
          caja("<b>Fórmula usada en el escáner:</b> sorpresa_z = (real − previsión) / σ(sorpresas pasadas del indicador). "
               "La señal es tanh(sorpresa_z / 1,5) × dirección del indicador × peso por impacto × decaimiento temporal "
               "(vida media de 5 días). Las malas noticias para EE. UU. pesan ×1,2 (asimetría). Mientras no haya "
               "historial suficiente (menos de 6 datos), se usa una escala heurística basada en el rango previsión-anterior.")]

    h += [P("3.2 Indicadores anticipados, coincidentes y rezagados", "h2"),
          P("El Leading Economic Index (LEI) del Conference Board combina diez indicadores diseñados para anticipar la "
            "actividad de EE. UU. con 6-9 meses de adelanto. Entre sus componentes confirmados están las horas semanales "
            "en manufacturas, las peticiones iniciales de subsidio y los nuevos pedidos de bienes de consumo. Completan la "
            "lista habitual el índice de nuevos pedidos del ISM, los bienes de capital no militares, los permisos de construcción, "
            "el S&amp;P 500, el índice de crédito, el diferencial entre el bono a 10 años y los Fed funds, y las expectativas "
            "del consumidor (conviene verificar esta parte en las notas técnicas del Conference Board)."),
          tabla([
              ["Tipo", "Ejemplos (calendario EE. UU.)", "Uso en el escáner"],
              ["Anticipado", "ISM manufacturero y de servicios, PMI, peticiones de subsidio, JOLTS, ADP, permisos de "
               "construcción, confianza del consumidor (Michigan/CB), Fed de Filadelfia, Empire State, bienes duraderos, IPP, curva 10a-2a, "
               "rendimiento a 2 años, tipo real", "Detectar el giro antes que el consenso"],
              ["Coincidente", "Nóminas no agrícolas, ventas minoristas, producción industrial, decisión de tipos",
               "Confirmar el estado actual"],
              ["Rezagado", "IPC e IPC subyacente, PCE, tasa de paro, salarios por hora, PIB",
               "Confirman la tendencia; guían a la Fed"],
          ], [2.4, 10, 4.6]),
          caja("<b>Regla de divergencia:</b> si los anticipados superan +0,15 mientras los rezagados están por debajo "
               "de −0,15, hay un posible giro alcista del USD; en el caso opuesto, un posible giro bajista (favorable a oro y BTC). "
               "Si ambos van en la misma dirección, la tendencia queda confirmada.")]

    h += [P("3.3 Nowcasting con modelos de factores dinámicos", "h2"),
          P("El Staff Nowcast de la Fed de Nueva York (lanzado en 2016 y renovado en 2023) usa un modelo de factores "
            "dinámicos sobre unas 37 series: extrae factores comunes latentes y, cuando un dato difiere de lo que el "
            "modelo esperaba, esa diferencia se trata como «noticia» que actualiza la estimación del PIB del trimestre. Su "
            "código es público. Es la forma más rigurosa de unificar indicadores anticipados y coincidentes, pero exige "
            "datos con historia larga y una calibración cuidadosa. <b>En la versión 1 usamos una aproximación ligera</b>: "
            "z-scores del cambio reciente de cada serie de FRED, agregados por tipo de indicador. Un modelo de factores "
            "completo queda en la hoja de ruta.")]

    h += [P("3.4 Expectativas de tipos: rendimiento a 2 años y futuros de Fed funds", "h2"),
          P("El dólar ha seguido más de cerca al rendimiento a 2 años que al de 10 años, porque el tramo de 2 años "
            "refleja la política esperada de la Fed. El diferencial <b>2 años − Fed funds efectivo</b> funciona como "
            "termómetro: si es positivo, el mercado descuenta subidas; si es negativo, recortes. Los futuros y opciones de "
            "Fed funds (CME FedWatch) permiten cuantificar cuántos movimientos están descontados. Las fuentes advierten "
            "de que la correlación cambia con el régimen de mercado y no es estable."),
          caja("<b>En el escáner:</b> la señal combina el nivel del diferencial DGS2 − DFF (50 %) con su z-score de "
               "cambio a 20 sesiones (50 %), es decir, cuánto se ha revisado la expectativa. Es una de las señales con "
               "mayor peso dentro del bloque macro.")]

    h += [P("3.5 Sentimiento de noticias y comunicación de bancos centrales", "h2")]
    h += lista([
        "<b>Léxico (reglas):</b> es transparente, no tiene coste y es inmediato, pero falla con el contexto. "
        "«Trillion Dollar Words» (ACL 2023) muestra que las reglas rinden poco en la clasificación hawkish/dovish.",
        "<b>FinBERT y modelos financieros:</b> miden si el tono es positivo o negativo, pero no capturan bien la postura de "
        "política monetaria: «subida» puede ser hawkish o dovish según el contexto.",
        "<b>Clasificadores especializados</b> (FOMC-RoBERTa, modelos multibanco central, LLM con instrucciones): son la mejor opción "
        "actual. El FMI resume el tono con un sentimiento neto (H − D) / (H + D).",
        "<b>Evidencia en divisas:</b> el sentimiento causa en el sentido de Granger al tipo de cambio con retardos crecientes "
        "(FinNLP 2024). Aun así, un estudio de 2026 con FinBERT sobre el EUR/USD concluye que el texto aporta información "
        "útil, pero que <b>no basta por sí solo</b> para predecir el día siguiente.",
    ])
    h += [caja("<b>En el escáner (v1):</b> se usa un léxico bilingüe (inglés y español) con patrones de proximidad («dollar … "
               "rises»), filtrado por contexto de EE. UU., con el titular pesando el doble que el resumen y una vida "
               "media de 24 horas. Pesa solo el 15 % en el USD. Mejora prevista: sustituirlo por un clasificador "
               "hawkish/dovish basado en un LLM.")]

    h += [P("3.6 Posicionamiento (CFTC Commitments of Traders)", "h2"),
          P("El informe COT es semanal y llega con retraso, así que sirve poco a corto plazo. Las fuentes lo usan como "
            "indicador de contexto y como señal contraria en <b>extremos</b>: por ejemplo, posiciones netas especulativas con "
            "un z-score de 1 o 3 años en máximos. No es una señal autónoma y debe confirmarse con el precio, los tipos "
            "reales y el dólar. Queda en la hoja de ruta.")]

    h += [P("3.7 Técnico y momentum", "h2"),
          P("El momentum es un factor explícito en modelos profesionales: en el GRAM del World Gold Council explicó "
            "alrededor del 24 % de la variabilidad del oro en el primer semestre de 2026. Además, el técnico funciona "
            "como filtro: evita operar un sesgo macro contra una tendencia de precio fuerte. El escáner usa medias de "
            "20, 50 y 200 sesiones, momentum a 20 sesiones ajustado por volatilidad y RSI(14) como aviso de sobrecompra o sobreventa.")]

    # 4. Oro y BTC
    h += [P("4. Aplicación al oro y al bitcoin", "h1"),
          P("4.1 Oro (XAU/USD)", "h2"),
          P("El GRAM del World Gold Council es una regresión de los rendimientos mensuales del oro sobre cuatro bloques: "
            "expansión económica, riesgo e incertidumbre, coste de oportunidad (tipos y dólar) y momentum. Puntos "
            "relevantes de sus publicaciones:")]
    h += lista([
        "El oro gana atractivo cuando bajan los rendimientos de los bonos o se debilita el dólar, y lo pierde en el caso contrario.",
        "La relación con los tipos reales de EE. UU. fue muy estrecha entre 2007 y 2022, pero <b>se ha debilitado</b>: en "
        "el primer semestre de 2026 los tipos explicaron solo el 3 % de la variabilidad, frente al 14 % del dólar, el 24 % del "
        "momentum y un 30 % de «otros factores» que el modelo no recoge (compras de bancos centrales, geopolítica).",
        "En 2025 el riesgo geopolítico y la debilidad del dólar explicaron gran parte de la subida.",
    ])
    h += [caja("<b>Pesos del escáner para el oro:</b> USD invertido 35 % · tipos reales invertidos 20 % · aversión al "
               "riesgo (VIX) 10 % · técnico 25 % · noticias del oro 10 %. A la vista del GRAM 2026, conviene "
               "<b>recalibrar</b> dando más peso al dólar y al momentum y menos a los tipos reales; queda pendiente del backtest."),
          P("4.2 Bitcoin (BTC/USD)", "h2")]
    h += lista([
        "Un informe del personal de la Fed de Nueva York, con estudio de eventos intradía, concluye que el bitcoin <b>no responde "
        "de forma sistemática</b> a las noticias monetarias y macro, a diferencia de otros activos.",
        "Notas más recientes de analistas de mercado (Block Scholes, julio de 2026; no revisadas por pares) observan que vuelve la "
        "sensibilidad a las <b>sorpresas de IPC</b>: con una ventana de 12 publicaciones, explicarían cerca del 80 % del "
        "movimiento de la primera hora (ventas tras sorpresas al alza y subidas tras sorpresas a la baja).",
        "Otros factores: la liquidez global y de la Fed (con un adelanto citado de unas 10 semanas para la M2 global, sin "
        "estudio riguroso), el apetito de riesgo y la respuesta a las decisiones de la Fed (por ejemplo, +5,2 % en 24 horas "
        "tras el recorte de 50 pb de septiembre de 2024, según Kaiko).",
    ])
    h += [caja("<b>Pesos del escáner para BTC:</b> USD invertido 25 % · liquidez (balance de la Fed) 20 % · apetito de "
               "riesgo 15 % · técnico 30 % · noticias de BTC 10 %. Mejora prevista: un componente propio de "
               "<b>sorpresa de inflación</b> para BTC.")]

    # 5. Comparativa
    h += [P("5. Comparativa de metodologías", "h1"),
          tabla([
              ["Metodología", "Horizonte", "Complejidad", "Valor para USD", "Oro / BTC", "Versión 1"],
              ["Sorpresas estandarizadas", "Horas-días", "Baja", "Alto", "Alto / Medio (IPC)", "Sí"],
              ["Índice de sorpresas (CESI)", "Semanas", "Baja", "Alto (dirección)", "Medio", "Sí"],
              ["Anticipados frente a rezagados", "1-6 meses", "Media", "Alto (giros)", "Alto", "Sí"],
              ["Nowcasting (factores dinámicos)", "Trimestre", "Alta", "Medio-alto", "Medio", "Aproximado"],
              ["Diferencial 2a − Fed funds / FedWatch", "Días-meses", "Baja", "Muy alto", "Alto", "Sí (2a−FF)"],
              ["Sentimiento por léxico", "Horas", "Baja", "Bajo-medio", "Bajo-medio", "Sí"],
              ["Clasificador hawkish/dovish (LLM)", "Horas-días", "Media", "Medio-alto", "Medio", "Hoja de ruta"],
              ["Posicionamiento COT", "Semanas", "Baja", "Medio (extremos)", "Medio", "Hoja de ruta"],
              ["Técnico / momentum", "Días-semanas", "Baja", "Medio (filtro)", "Alto", "Sí"],
          ], [4.2, 2.1, 2.3, 2.8, 2.8, 2.8])]

    # 6. Diseño
    h += [P("6. Diseño del escáner (versión 1)", "h1"),
          P("El código está en el paquete <font face='Courier'>sentimiento_usd/</font> y se ejecuta con "
            "<font face='Courier'>python -m sentimiento_usd</font>. Genera un informe en consola, un HTML y, si se pide, un JSON."),
          tabla([
              ["Bloque", "Fuente", "Qué calcula", "Peso en el USD"],
              ["Calendario", "ForexFactory (página web o feed JSON) e Investing.com (endpoint AJAX)",
               "Sorpresas estandarizadas por indicador clasificado (27 tipos). Los datos de otras divisas del DXY entran con signo "
               "inverso y su peso en el índice (EUR 57,6 %, JPY 13,6 %…) atenuado al 50 %. Incluye la agenda de riesgo próxima.", "35 %"],
              ["Macro", "FRED (CSV público, sin clave)",
               "Z-score del cambio reciente en 12 series (curva, 2 años, tipo real, peticiones de subsidio, permisos, nóminas, paro, IPC "
               "subyacente…) más el diferencial 2a − Fed funds.", "25 %"],
              ["Noticias", "RSS: FXStreet, Investing.com, Google News",
               "Léxico bilingüe con filtro de EE. UU. y decaimiento de 24 horas; sentimiento propio para oro y BTC.", "15 %"],
              ["Técnico", "Yahoo Finance (DXY, GC=F, BTC-USD); Binance como respaldo",
               "Medias de 20, 50 y 200 sesiones, momentum ajustado por volatilidad, RSI y correlaciones a 60 días.", "25 %"],
          ], [2.3, 4.0, 8.5, 2.2]),
          P("Salidas principales:", "h2")]
    h += lista([
        "Puntuación de −1 a +1 y sesgo (ALCISTA, NEUTRAL o BAJISTA, con umbral ±0,20) para USD, oro y BTC, con el aporte de cada bloque.",
        "Índice de sorpresas del USD en una ventana de 90 días (−100 a +100), con un historial que se guarda en disco y "
        "se amplía en cada ejecución.",
        "Puntuación por tipo de indicador (anticipado, coincidente, rezagado) y diagnóstico de divergencia.",
        "Agenda de los próximos eventos, con la implicación de cada uno («si sale alto: USD↑ Oro↓ BTC↓»).",
        "Lista de señales que explican la puntuación (dato, previsión, efecto).",
    ])

    # 7. Limitaciones
    h += [P("7. Limitaciones y riesgos", "h1")]
    h += lista([
        "<b>Los pesos no están calibrados todavía</b>: se basan en la literatura y el criterio de mercado. El siguiente paso "
        "imprescindible es el backtest.",
        "<b>Las fuentes web no tienen una API oficial.</b> ForexFactory e Investing.com pueden bloquear las peticiones automáticas "
        "(Cloudflare). La herramienta usa caché, fuentes alternativas y degrada de forma controlada si falta alguna.",
        "<b>Las relaciones cambian con el régimen de mercado.</b> La correlación entre oro y tipos reales, o entre dólar y bono a 2 años, ha cambiado con el tiempo.",
        "La reacción a un dato es casi inmediata: el escáner sirve para <b>sesgo y preparación</b>, no para operar la "
        "noticia al milisegundo.",
        "Esto no es asesoramiento financiero: es una herramienta de apoyo a la decisión.",
    ])

    # 8. Hoja de ruta
    h += [P("8. Hoja de ruta propuesta", "h1"),
          tabla([
              ["Prioridad", "Mejora", "Motivo"],
              ["1", "Backtest y calibración: regresión de los rendimientos de DXY, oro y BTC a 1, 5 y 20 días sobre cada bloque",
               "Sustituir los pesos heurísticos por pesos estimados con datos"],
              ["2", "Probabilidades de la Fed (futuros de Fed funds o FedWatch)", "Es el canal más directo hacia el dólar"],
              ["3", "Clasificador hawkish/dovish con LLM para titulares y discursos de la Fed", "Supera claramente al léxico"],
              ["4", "Componente de sorpresa de IPC específico para BTC", "Evidencia reciente de mayor sensibilidad"],
              ["5", "Posicionamiento COT (USD, oro y BTC en el CME) con z-scores de 1 y 3 años", "Señal contraria en extremos"],
              ["6", "Alertas (Telegram o correo) antes y después de los eventos de 3 toros", "Uso operativo diario"],
              ["7", "Nowcast con un modelo de factores dinámicos sencillo", "Unificar mejor anticipados y coincidentes"],
          ], [1.8, 9.2, 6.0])]

    # 9. Fuentes
    h += [P("9. Fuentes consultadas", "h1")]
    fuentes = [
        "Andersen, Bollerslev, Diebold y Vega (2003), «Micro Effects of Macro Announcements: Real-Time Price Discovery in "
        "Foreign Exchange», AER 93(1). NBER WP 8959: https://www.nber.org/papers/w8959",
        "Business Insider: descripción del Citi Economic Surprise Index: https://businessinsider.in/the-state-of-the-world-as-seen-through-citis-economic-surprise-indices/articleshow/27867628.cms",
        "Doganov, tesis (Erasmus): sorpresas económicas y tipos de cambio: https://thesis.eur.nl/pub/12870/",
        "Cambridge FX Initiative, «US interest rate surprises and currency returns»: https://www.jbs.cam.ac.uk/centres/ceam/research/the-cambridge-foreign-exchange-initiative/fx-initiative-research/us-interest-rate-surprises-and-currency-returns/",
        "Fed de Nueva York, Staff Nowcast (SR 830 y documento técnico de 2023): https://www.newyorkfed.org/research/staff_reports/sr830",
        "Conference Board, LEI de EE. UU. (notas técnicas): https://www.conference-board.org/topics/us-leading-indicators",
        "World Gold Council, Gold Mid-Year Outlook 2026: https://www.gold.org/goldhub/research/gold-mid-year-outlook-2026",
        "World Gold Council, Gold Market Commentary, agosto de 2025: https://www.gold.org/goldhub/research/gold-market-commentary-august-2025",
        "Fed de Nueva York, Staff Report 1052 (bitcoin y noticias macro): https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr1052.pdf",
        "Block Scholes, «Is Bitcoin showing greater sensitivity to US CPI releases again?»: https://www.blockscholes.com/institutional-research/is-bitcoin-showing-greater-sensitivity-to-us-cpi-releases-again",
        "Kaiko Research, el recorte de la Fed impulsa el apetito de riesgo: https://research.kaiko.com/insights/feds-jumbo-rate-cut-boosts-risk-on-sentiment",
        "Shah et al. (ACL 2023), «Trillion Dollar Words»: https://aclanthology.org/2023.acl-long.368.pdf",
        "FMI, documento de trabajo WP/2025/109 sobre la comunicación de los bancos centrales: https://www.imf.org/en/Publications/WP",
        "FinNLP 2024: el sentimiento y el tipo de cambio (causalidad de Granger): https://aclanthology.org/2024.finnlp-1.10.pdf",
        "Tesis (LIU Brooklyn, 2026): FinBERT y predicción del EUR/USD: https://digitalcommons.liu.edu/brooklyn_fulltext_master_theses/55",
        "FXEmpire, el COT como indicador contrario: https://www.fxempire.com/news/article/contrarian-indicator-speculative-bets-drive-dollar-gold-british-pound-to-extreme-position-levels-521310",
        "CME Group, factores que mueven los rendimientos del Tesoro: https://www.cmegroup.com/insights/economic-research/2024/five-major-factors-that-can-swing-treasury-yields.html",
    ]
    h += [Paragraph(f, E["nota"], bulletText="–") for f in fuentes]
    h += [Spacer(1, 8), P("Nota: algunas cifras proceden de resúmenes secundarios o de notas de analistas sin revisión "
                          "por pares; se indica cuándo es así. Conviene verificarlas en la fuente original antes "
                          "de basar decisiones en ellas.", "nota")]
    return h


def main():
    doc = SimpleDocTemplate(str(SALIDA), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=1.8 * cm, bottomMargin=2 * cm,
                            title="Metodologías para anticipar la tendencia del USD",
                            author="Escáner de sentimiento USD")
    doc.build(contenido(), onFirstPage=pie, onLaterPages=pie)
    print(f"PDF generado: {SALIDA}")


if __name__ == "__main__":
    main()
