from datetime import datetime, timezone
from pathlib import Path

import pytest

from sentimiento_usd.analisis import calendario, compuesto, noticias as an_not
from sentimiento_usd.demo import datos_demo
from sentimiento_usd.fuentes import forexfactory, investing, noticias
from sentimiento_usd.modelos import Evento
from sentimiento_usd import reporte
from sentimiento_usd.utilidades import parsear_numero

FIX = Path(__file__).parent / "fixtures"
AHORA = datetime(2026, 11, 28, 12, tzinfo=timezone.utc)


@pytest.mark.parametrize("txt,esperado", [
    ("1.2%", 1.2), ("-0,3%", -0.3), ("250K", 250_000), ("7.67M", 7.67e6),
    ("1,234.5", 1234.5), ("1.234,5", 1234.5), ("49,1", 49.1), ("", None), ("-", None),
    ("1,234", 1234), ("0,3", 0.3),
])
def test_parsear_numero(txt, esperado):
    assert parsear_numero(txt) == pytest.approx(esperado) if esperado is not None else parsear_numero(txt) is None


@pytest.mark.parametrize("titulo,nombre", [
    ("Core CPI m/m", "IPC subyacente"),
    ("CPI y/y", "IPC"),
    ("Non-Farm Employment Change", "Nóminas no agrícolas (NFP)"),
    ("ADP Non-Farm Employment Change", "Nóminas ADP"),
    ("Unemployment Claims", "Peticiones de subsidio"),
    ("PMI manufacturero del ISM (Oct)", "PMI manufacturero ISM"),
    ("Tasa de desempleo (Oct)", "Tasa de desempleo"),
    ("Federal Funds Rate", "Decisión de tipos Fed"),
    ("Main Refinancing Rate", "Decisión de tipos (banco central)"),
])
def test_clasificar(titulo, nombre):
    assert calendario.clasificar(titulo).nombre == nombre


def test_clasificar_ignora():
    assert calendario.clasificar("Crude Oil Inventories") is None
    assert calendario.clasificar("Shipping index") is None   # 'ppi' dentro de una palabra


def test_forexfactory_json():
    ev = forexfactory.parsear_json((FIX / "ff_semana.json").read_text())
    assert len(ev) == 5
    ism = ev[0]
    assert ism.divisa == "USD" and ism.impacto == 3 and ism.actual == 49.1 and ism.prevision == 48.5
    assert ev[3].actual is None and ev[3].prevision == 0.3


def test_forexfactory_html_embebido():
    html = ('<script>window.calendarComponentStates[1] = {days: [{"date":"x","events":'
            '[{"id":1,"name":"CPI m/m","currency":"USD","impactName":"high","actual":"0.4%",'
            '"forecast":"0.3%","previous":"0.2%","dateline":1764000000}]}]};</script>')
    ev = forexfactory.parsear_html(html)
    assert len(ev) == 1 and ev[0].actual == 0.4 and ev[0].impacto == 3


def test_investing_parser():
    ev = investing.parsear((FIX / "investing.html").read_text())
    assert [e.divisa for e in ev] == ["USD", "USD", "EUR"]
    assert ev[0].impacto == 3 and ev[0].actual == 49.1 and ev[0].prevision == 48.5
    assert ev[1].actual == 4.2
    assert ev[2].actual is None and ev[2].impacto == 2


def test_sorpresa_y_direccion():
    nfp = Evento(AHORA, "USD", "Non-Farm Employment Change", 3, 250e3, 180e3, 200e3, "250K", "180K", "200K")
    paro = Evento(AHORA, "USD", "Unemployment Rate", 3, 4.3, 4.1, 4.1, "4.3%", "4.1%", "4.1%")
    assert calendario.sorpresa(nfp) > 0.9
    comp, _, _ = calendario.analizar([nfp], AHORA)
    assert comp.puntuacion > 0          # NFP fuerte => USD alcista
    comp, _, _ = calendario.analizar([paro], AHORA)
    assert comp.puntuacion < 0          # paro más alto => USD bajista


def test_dato_extranjero_invierte_signo():
    eur = Evento(AHORA, "EUR", "CPI y/y", 3, 2.6, 2.3, 2.3, "2.6%", "2.3%", "2.3%")
    comp, _, _ = calendario.analizar([eur], AHORA)
    assert comp.puntuacion < 0          # inflación europea alta => EUR sube => DXY baja


def test_sorpresa_estandarizada_con_historial():
    ev = Evento(AHORA, "USD", "CPI m/m", 3, 0.4, 0.3, 0.3, "0.4%", "0.3%", "0.3%")
    h = {calendario.clave_historial(ev): {f"2026-0{i}-01T00:00:00+00:00": d
                                         for i, d in enumerate([0.1, -0.1, 0.2, -0.2, 0.1, -0.1, 0.0], 1)}}
    s = calendario.sorpresa(ev, h)
    assert 0 < s < 1


def test_agenda_y_fusion():
    ff = forexfactory.parsear_json((FIX / "ff_semana.json").read_text())
    inv = investing.parsear((FIX / "investing.html").read_text())
    todos = calendario.fusionar(ff, inv)
    # el ISM aparece en ambas fuentes (EN/ES) y se deduplica
    assert sum(1 for e in todos if calendario.clasificar(e.titulo)
               and calendario.clasificar(e.titulo).nombre == "PMI manufacturero ISM") == 1
    _, agenda, _ = calendario.analizar(todos, AHORA)
    assert any("CPI" in it.evento.titulo for it in agenda)


def test_rss_y_sentimiento():
    ns = noticias.parsear_rss((FIX / "rss.xml").read_text(), "test")
    assert len(ns) == 3 and ns[0].resumen == "The greenback gained"
    r = an_not.analizar(ns, AHORA)
    assert r["USD"].puntuacion > 0
    assert r["ORO"].puntuacion < 0
    assert r["BTC"].puntuacion > 0


def test_pipeline_demo_completo(tmp_path):
    res = compuesto.analizar(datos_demo(AHORA), AHORA)
    for a in (res.usd, res.oro, res.btc):
        assert -1 <= a.puntuacion <= 1
        assert a.sesgo in {"ALCISTA", "BAJISTA", "NEUTRAL"}
    assert res.agenda and res.indice_sorpresas is not None
    reporte.guardar_html(res, tmp_path / "r.html")
    reporte.guardar_json(res, tmp_path / "r.json")
    assert "Escáner" in (tmp_path / "r.html").read_text()
    assert reporte.consola(res)


def test_otros_dolares_no_cuentan_como_usd():
    from sentimiento_usd.fuentes.noticias import Noticia
    ns = [Noticia("Canadian Dollar draws support from BoC rate hike bets", "", "", AHORA, "t"),
          Noticia("El dólar canadiense cae en una jornada festiva", "", "", AHORA, "t")]
    assert not an_not.analizar(ns, AHORA)["USD"].senales


def test_fred_api_json():
    from sentimiento_usd.fuentes import fred
    s = fred.parsear_api('{"observations":[{"date":"2026-01-01","value":"4.1"},'
                         '{"date":"2026-02-01","value":"."}]}')
    assert len(s) == 1 and s.iloc[0] == 4.1
