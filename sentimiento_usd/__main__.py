"""Uso:  python -m sentimiento_usd [--demo] [--html informe.html] [--json salida.json]"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import reporte
from .analisis import compuesto


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="sentimiento_usd",
                                 description="Escáner de sentimiento del dólar y su impacto en oro y BTC")
    ap.add_argument("--demo", action="store_true", help="usar datos sintéticos (sin internet)")
    ap.add_argument("--html", type=Path, default=Path("informe_sentimiento.html"),
                    help="ruta del informe HTML (por defecto informe_sentimiento.html)")
    ap.add_argument("--json", type=Path, help="guardar también el resultado en JSON")
    ap.add_argument("--refresco", type=int, metavar="SEG",
                    help="el HTML se recarga solo cada SEG segundos (útil al publicarlo en una web)")
    ap.add_argument("--sin-investing", action="store_true")
    ap.add_argument("--sin-forexfactory", action="store_true")
    ap.add_argument("--sin-noticias", action="store_true")
    ap.add_argument("--sin-macro", action="store_true")
    ap.add_argument("--sin-youtube", action="store_true")
    ap.add_argument("--detalle", type=int, default=6, help="señales a mostrar por bloque")
    a = ap.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if a.demo:
        from .demo import datos_demo
        datos = datos_demo()
    else:
        from .recolector import recolectar
        print("Descargando datos…")
        datos = recolectar(usar_investing=not a.sin_investing,
                           usar_forexfactory=not a.sin_forexfactory,
                           usar_noticias=not a.sin_noticias, usar_macro=not a.sin_macro,
                           usar_youtube=not a.sin_youtube)
        print()
        if not datos.eventos and not datos.precios and not datos.series_fred:
            print("ERROR: no se pudo descargar ninguna fuente; no se genera informe.", file=sys.stderr)
            return 2   # en la web se mantiene la última versión publicada

    res = compuesto.analizar(datos)
    if not a.demo:
        from .analisis import youtube
        youtube.guardar_historial(datos.historial_youtube,
                                  {"ORO": res.oro.componentes["youtube"], "BTC": res.btc.componentes["youtube"]},
                                  res.generado)
    print(reporte.consola(res, a.detalle))
    reporte.guardar_html(res, a.html, a.refresco)
    print(f"\nInforme HTML: {a.html.resolve()}")
    if a.json:
        reporte.guardar_json(res, a.json)
        print(f"JSON: {a.json.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
