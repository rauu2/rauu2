"""Descarga todas las fuentes y prepara los datos de entrada del análisis."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from . import config
from .analisis import calendario, youtube as an_youtube
from .analisis.compuesto import DatosEntrada
from .fuentes import forexfactory, fred, investing, noticias, precios, youtube


def recolectar(usar_investing: bool = True, usar_forexfactory: bool = True,
               usar_noticias: bool = True, usar_macro: bool = True,
               usar_precios: bool = True, usar_youtube: bool = True, log=print) -> DatosEntrada:
    d = DatosEntrada()
    listas = []

    if usar_forexfactory:
        try:
            ev = forexfactory.obtener()
            listas.append(ev)
            log(f"  ✓ ForexFactory: {len(ev)} eventos")
        except Exception as exc:  # noqa: BLE001
            d.errores.append(str(exc))
            log(f"  ✗ ForexFactory: {exc}")
    if usar_investing:
        try:
            ev = investing.obtener()
            listas.append(ev)
            log(f"  ✓ Investing.com: {len(ev)} eventos")
        except Exception as exc:  # noqa: BLE001
            d.errores.append(f"Investing.com: {exc}")
            log(f"  ✗ Investing.com: {exc}")
    d.eventos = calendario.fusionar(*listas)

    d.historial = calendario.cargar_historial()
    nuevos = calendario.actualizar_historial(d.historial, d.eventos)
    if nuevos:
        calendario.guardar_historial(d.historial)
    log(f"  · Historial de sorpresas: {sum(len(v) for v in d.historial.values())} datos (+{nuevos})")

    if usar_macro:
        codigos = {s.codigo for s in config.SERIES_FRED}
        codigos |= {config.SERIE_VIX, config.SERIE_LIQUIDEZ, config.SERIE_TIPO_REAL,
                    config.SERIE_FED_FUNDS}
        def bajar(c):
            try:
                return c, fred.obtener(c), None
            except Exception as exc:  # noqa: BLE001
                return c, None, exc

        ok = 0
        with ThreadPoolExecutor(max_workers=6) as pool:
            for c, serie, exc in pool.map(bajar, sorted(codigos)):
                if serie is not None:
                    d.series_fred[c] = serie
                    ok += 1
                else:
                    d.errores.append(f"FRED {c}: {exc}")
        log(f"  {'✓' if ok else '✗'} FRED: {ok}/{len(codigos)} series")

    if usar_precios:
        for activo, ticker in config.TICKERS.items():
            try:
                d.precios[activo] = precios.obtener(ticker)
                log(f"  ✓ Precio {activo}: {d.precios[activo].iloc[-1]:,.2f}")
            except Exception as exc:  # noqa: BLE001
                d.errores.append(f"Precio {activo}: {exc}")
                log(f"  ✗ Precio {activo}: {exc}")

    if usar_noticias:
        d.noticias, errs = noticias.obtener(config.FEEDS_NOTICIAS)
        d.errores += errs
        log(f"  {'✓' if d.noticias else '✗'} Noticias: {len(d.noticias)} titulares")

    if usar_youtube:
        try:
            videos, d.info_youtube, errs = youtube.obtener(log=log)
            d.errores += errs
            for e in errs:
                log(f"    ✗ {e}")
            cliente = an_youtube.cliente_ia()
            d.lecturas_youtube = an_youtube.leer_videos(videos, cliente, d.errores)
            d.historial_youtube = an_youtube.cargar_historial()
            ia = sum(l.metodo == "ia" for l in d.lecturas_youtube)
            log(f"  · YouTube analizado: {ia} con IA (Claude), {len(d.lecturas_youtube) - ia} con léxico")
        except Exception as exc:  # noqa: BLE001
            d.errores.append(f"YouTube: {exc}")
            log(f"  ✗ YouTube: {exc}")
    return d
