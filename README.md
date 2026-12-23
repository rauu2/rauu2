# Escáner de sentimiento del dólar → oro y bitcoin

Herramienta en Python que estima el **sesgo del USD** y lo traslada a **oro (XAU/USD)** y
**bitcoin (BTC/USD)** a partir de:

| Bloque | Fuente | Qué mide |
|---|---|---|
| Calendario | [ForexFactory](https://www.forexfactory.com/calendar) e [Investing.com](https://es.investing.com/economic-calendar) | Sorpresas (dato real vs previsión) estandarizadas, por tipo de indicador |
| Macro | FRED (Fed de St. Louis, sin API key) | Tendencia de indicadores **anticipados, coincidentes y rezagados** + diferencial 2 años − Fed funds |
| Noticias | RSS (FXStreet, Investing, Google News) | Tono hawkish/dovish y "dólar sube/cae" (EN + ES) |
| Técnico | Yahoo Finance (DXY, GC=F, BTC-USD) | Medias 20/50/200, momentum, RSI, correlaciones |
| YouTube | Tus suscripciones + canales nuevos sobre oro/BTC | Qué esperan los creadores de contenido (alcista/bajista), consenso extremo y giros de opinión |

La metodología está documentada en **[docs/informe_metodologias.pdf](docs/informe_metodologias.pdf)**.

## Instalación

```bash
pip install -r requirements.txt
```

## Uso

```bash
python -m sentimiento_usd
```

Genera el resumen en consola y `informe_sentimiento.html` (ábrelo en el navegador).

Otras opciones:

```bash
python -m sentimiento_usd --demo
```

```bash
python -m sentimiento_usd --json resultado.json --html mi_informe.html
```

```bash
python -m sentimiento_usd --sin-investing --sin-noticias
```

`--demo` usa datos sintéticos (sirve para ver el informe sin internet).

## Web que se actualiza sola (GitHub Pages)

El workflow `.github/workflows/escaner.yml` ejecuta el escáner **cada 30 minutos** en los servidores de GitHub
y publica el informe en `https://<usuario>.github.io/<repositorio>/` (también `datos.json` y el PDF).
La página se recarga sola cada 30 minutos.

El informe se publica en la rama `gh-pages`. Si la web no aparece, revisa Settings → Pages →
Source: *Deploy from a branch* → `gh-pages` / `(root)`. Para forzar una actualización:
Actions → "Escáner de sentimiento" → **Run workflow**.

Notas: el cron de GitHub puede retrasarse unos minutos; con plan gratuito, Pages requiere repositorio público
(con GitHub Pro/Team también funciona en privado). Si en una ejecución fallan todas las fuentes, no se publica
nada y la web conserva la última versión.

## Bloque YouTube (suscripciones y canales nuevos)

El escáner "ve" los vídeos recientes (7 días) de:

1. **Tus suscripciones**: solo se usan los vídeos que hablan de oro, BTC, el dólar o la Fed.
2. **Canales fijos** que añadas en `YOUTUBE_CANALES` (`config.py`).
3. **Canales nuevos**: cada 6 h se buscan vídeos con las consultas de `YOUTUBE_BUSQUEDAS`
   ("XAUUSD análisis", "bitcoin price prediction"…). Un canal que aparece en 2 o más vídeos distintos pasa a
   seguirse automáticamente, y el informe muestra el ranking de **canales recomendados** que aún no sigues.

De cada vídeo lee título, descripción y **transcripción**, y estima si el autor es alcista o bajista con el oro y con
BTC. Con `ANTHROPIC_API_KEY` lo hace **Claude** (lee la transcripción entera, una sola vez por vídeo, y guarda el
resultado); sin ella, un léxico de frases de analista en español e inglés. La puntuación pesa más lo reciente,
tus suscripciones y los vídeos con más vistas, y entra en oro y BTC con un 10 % (`PESOS_ORO`/`PESOS_BTC`).

Avisos para anticiparse:
- **Consenso extremo**: si ≥80 % de los vídeos opinan lo mismo, se avisa. El exceso de unanimidad suele
  ser señal **contraria** (el mercado ya está posicionado).
- **Giro de sentimiento**: si la puntuación cambia ≥0,30 en 3 días. Los cambios de opinión suelen adelantarse al precio.

### Configuración

Todo es opcional; sin credenciales el bloque simplemente no puntúa.

1. En [Google Cloud Console](https://console.cloud.google.com/), crea un proyecto, activa **YouTube Data API v3**
   y crea una **clave de API**. Guárdala como secreto `YT_API_KEY` (Settings → Secrets and variables → Actions).
2. Para tus suscripciones, elige una opción:
   - **Sencilla**: en YouTube → Configuración → Privacidad, desmarca "Mantener todas mis suscripciones en privado" y guarda
     el id de tu canal (`UC…`, en youtube.com/account_advanced) como secreto `YT_CANAL_ID`.
   - **Privada (OAuth)**: crea un "ID de cliente OAuth" de tipo *Aplicación de escritorio*, descarga el JSON y ejecuta
     `python herramientas/youtube_autorizar.py client_secret.json`. Guarda los tres valores que imprime
     (`YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`). Publica la app (pantalla de consentimiento → "En producción"):
     en modo "Prueba" el token caduca a los 7 días.
3. Opcional, análisis con Claude: guarda `ANTHROPIC_API_KEY` como secreto. En tu PC también puedes usar
   `ant auth login   # o define ANTHROPIC_API_KEY, CLI ant: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart`.
   Usa `claude-opus-5-6` (cambia `YOUTUBE_MODELO_IA` si quieres otro), analiza como máximo 20 vídeos nuevos
   por ejecución y nunca repite un vídeo ya analizado. Ese modelo requiere retención de datos de 30 días en la cuenta de API.

**Cuota**: la API gratuita da 10.000 unidades al día. Cada búsqueda gasta 100 y se repite cada 6 h
(6 búsquedas × 4 = 2.400/día). Las suscripciones gastan ~1 unidad al día. Los vídeos de cada canal se leen por RSS, sin cuota.

**Transcripciones**: YouTube bloquea a menudo las descargas desde servidores en la nube (como GitHub Actions). Si eso
pasa, se usa título + descripción y se reintenta en la siguiente ejecución. En tu PC no suele ocurrir.

`--sin-youtube` desactiva el bloque.

### Usarlo desde tu bot de trading

`datos.json` (y `--json`) incluye una sección `youtube`:

```json
"youtube": {
  "oro": {"puntuacion": 0.28, "videos": 12, "pct_alcista": 0.67, "pct_bajista": 0.33,
          "variacion_3d": 0.48, "avisos": ["..."],
          "top_videos": [{"titulo": "...", "valor": 0.62, "enlace": "...", "metodo": "ia", "motivo": "..."}]},
  "btc": {...},
  "canales_nuevos": [{"nombre": "...", "apariciones": 4, "enlace": "..."}]
}
```

Úsalo como **filtro o confirmación**, no como señal de entrada: por ejemplo, reducir tamaño cuando hay consenso extremo
a favor de tu operación, o esperar confirmación técnica cuando `variacion_3d` indica un giro en contra.

## Cómo leer la salida

- **Puntuación −1…+1** por activo y sesgo ALCISTA / NEUTRAL / BAJISTA (umbral ±0,20), con el aporte de cada bloque.
- **Índice de sorpresas USD** (estilo Citi, 90 días): >0 los datos de EE. UU. vienen mejor de lo esperado.
  Se construye con el historial que se guarda en `~/.cache/sentimiento_usd/` y mejora cuanto más se usa.
- **Anticipados vs rezagados**: si los anticipados giran antes que los rezagados, avisa de un posible cambio de tendencia.
- **Próximos eventos**: qué implica que el dato salga por encima de lo previsto (p. ej. `USD↑ Oro↓ BTC↓`).

## Ajustes

Todo lo configurable está en `sentimiento_usd/config.py`: indicadores y su dirección, pesos por bloque y por activo,
series de FRED, feeds de noticias y umbrales.

## Estructura

```
sentimiento_usd/
  fuentes/     forexfactory, investing, fred, precios, noticias, youtube
  analisis/    calendario, macro, noticias, tecnico, youtube, compuesto
  reporte.py   consola / HTML / JSON
docs/          informe de investigación (PDF) y su generador
herramientas/ youtube_autorizar.py (token OAuth para suscripciones privadas)
tests/         pruebas con datos de ejemplo
```

## Avisos

- ForexFactory e Investing.com no ofrecen API oficial y pueden bloquear peticiones automáticas; la herramienta usa caché
  (30 min), fuentes alternativas y sigue funcionando con las que estén disponibles.
- Los pesos aún no están calibrados con backtest (ver hoja de ruta en el PDF).
- Herramienta de apoyo al análisis; **no es asesoramiento financiero**.
