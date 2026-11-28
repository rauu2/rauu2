# Escáner de sentimiento del dólar → oro y bitcoin

Herramienta en Python que estima el **sesgo del USD** y lo traslada a **oro (XAU/USD)** y
**bitcoin (BTC/USD)** a partir de:

| Bloque | Fuente | Qué mide |
|---|---|---|
| Calendario | [ForexFactory](https://www.forexfactory.com/calendar) e [Investing.com](https://es.investing.com/economic-calendar) | Sorpresas (dato real vs previsión) estandarizadas, por tipo de indicador |
| Macro | FRED (Fed de St. Louis, sin API key) | Tendencia de indicadores **anticipados, coincidentes y rezagados** + diferencial 2 años − Fed funds |
| Noticias | RSS (FXStreet, Investing, Google News) | Tono hawkish/dovish y "dólar sube/cae" (EN + ES) |
| Técnico | Yahoo Finance (DXY, GC=F, BTC-USD) | Medias 20/50/200, momentum, RSI, correlaciones |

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
  fuentes/     forexfactory, investing, fred, precios, noticias
  analisis/    calendario, macro, noticias, tecnico, compuesto
  reporte.py   consola / HTML / JSON
docs/          informe de investigación (PDF) y su generador
tests/         pruebas con datos de ejemplo
```

## Avisos

- ForexFactory e Investing.com no ofrecen API oficial y pueden bloquear peticiones automáticas; la herramienta usa caché
  (30 min), fuentes alternativas y sigue funcionando con las que estén disponibles.
- Los pesos aún no están calibrados con backtest (ver hoja de ruta en el PDF).
- Herramienta de apoyo al análisis; **no es asesoramiento financiero**.
