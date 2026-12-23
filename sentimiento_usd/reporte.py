"""Salida del escáner: consola, HTML autocontenido y JSON."""
from __future__ import annotations

import html
import json
from pathlib import Path

from . import config
from .analisis.compuesto import LecturaActivo, Resultado

_C = {"ALCISTA": "\033[92m", "BAJISTA": "\033[91m", "NEUTRAL": "\033[93m",
      "b": "\033[1m", "d": "\033[2m", "r": "\033[0m"}

_NOMBRES = {"calendario": "Calendario (sorpresas)", "macro": "Macro FRED", "noticias": "Noticias",
            "tecnico": "Técnico", "usd_inverso": "USD (inverso)", "tipos_reales_inverso": "Tipos reales (inv.)",
            "aversion_riesgo": "Aversión al riesgo", "apetito_riesgo": "Apetito de riesgo",
            "liquidez": "Liquidez Fed", "youtube": "YouTube"}


def _barra(p: float, ancho: int = 20) -> str:
    mitad = ancho // 2
    n = round(abs(p) * mitad)
    if p >= 0:
        return " " * mitad + "│" + "█" * n + " " * (mitad - n)
    return " " * (mitad - n) + "█" * n + "│" + " " * mitad


def _impl_evento(ind_dir: int, divisa: str) -> str:
    """Qué significa un dato por ENCIMA de lo previsto para USD, oro y BTC."""
    usd = ind_dir if divisa == "USD" else -ind_dir
    if usd > 0:
        return "Si sale ALTO: USD↑ Oro↓ BTC↓"
    return "Si sale ALTO: USD↓ Oro↑ BTC↑"


def _agenda_relevante(r: Resultado, minimo: float = 0.15):
    """Solo eventos con peso real sobre el USD (oculta datos menores de otras divisas)."""
    return [it for it in r.agenda if it.relevancia >= minimo]


def consola(r: Resultado, detalle: int = 5) -> str:
    c = _C
    out = [f"{c['b']}══ ESCÁNER DE SENTIMIENTO USD · ORO · BTC ══{c['r']}  "
           f"{c['d']}{r.generado:%Y-%m-%d %H:%M} UTC{c['r']}", ""]
    for a in (r.usd, r.oro, r.btc):
        out.append(f"{c['b']}{a.activo:<4}{c['r']} {_barra(a.puntuacion)} "
                   f"{a.puntuacion:+.2f}  {c[a.sesgo]}{c['b']}{a.sesgo}{c['r']}")
        partes = ", ".join(f"{_NOMBRES.get(k, k)} {v:+.2f}" for k, v in
                           sorted(a.contribuciones.items(), key=lambda kv: -abs(kv[1])))
        out.append(f"     {c['d']}{partes}{c['r']}")
    out.append("")
    if r.indice_sorpresas is not None:
        out.append(f"{c['b']}Índice de sorpresas USD (tipo Citi, 90d):{c['r']} {r.indice_sorpresas:+.1f}")
    pt = r.por_tipo.get("combinado", {})
    if pt:
        out.append(f"{c['b']}Por tipo de indicador:{c['r']} " +
                   "  ".join(f"{t} {v:+.2f}" for t, v in pt.items()))
    out.append(f"{c['b']}Diagnóstico:{c['r']} {r.divergencia}")
    if r.correlaciones:
        out.append(f"{c['d']}Correlación 60d: " + ", ".join(
            f"{k} {v:+.2f}" for k, v in r.correlaciones.items() if v is not None) + c["r"])

    comp = r.usd.componentes
    for nombre in ("calendario", "macro", "noticias"):
        if nombre in comp and comp[nombre].senales:
            out += ["", f"{c['b']}▸ {_NOMBRES[nombre]}{c['r']}"]
            for s in comp[nombre].senales[:detalle]:
                col = c["ALCISTA"] if s.valor > 0.05 else c["BAJISTA"] if s.valor < -0.05 else c["d"]
                tipo = f"[{s.tipo[:4]}] " if s.tipo else ""
                out.append(f"  {col}{s.valor:+.2f}{c['r']} {c['d']}{tipo}{c['r']}{s.descripcion}")

    for a in (r.oro, r.btc):
        comp_yt = a.componentes.get("youtube")
        diag = r.youtube.get(a.activo)
        if not comp_yt or not comp_yt.senales:
            continue
        out += ["", f"{c['b']}▸ YouTube {a.activo}{c['r']}  {comp_yt.puntuacion:+.2f}  "
                    f"{c['d']}{diag.videos} vídeos con opinión · {diag.pct_alcista:.0%} alcistas / "
                    f"{diag.pct_bajista:.0%} bajistas{c['r']}"]
        for aviso in diag.avisos:
            out.append(f"  {c['b']}⚠ {aviso}{c['r']}")
        for s_ in comp_yt.senales[:detalle]:
            col = c["ALCISTA"] if s_.valor > 0.05 else c["BAJISTA"] if s_.valor < -0.05 else c["d"]
            out.append(f"  {col}{s_.valor:+.2f}{c['r']} {c['d']}[{s_.extra.get('metodo')}]{c['r']} "
                       f"{s_.descripcion[:110]}")
    info = r.info_youtube
    if info and info.canales_nuevos:
        out += ["", f"{c['b']}▸ Canales nuevos recomendados (oro/BTC){c['r']}"]
        for cn in info.canales_nuevos[:6]:
            out.append(f"  {cn['apariciones']:>2} vídeos  {cn['nombre']}  {c['d']}{cn['enlace']}{c['r']}")

    if r.agenda:
        out += ["", f"{c['b']}▸ Próximos eventos de riesgo{c['r']}"]
        for it in _agenda_relevante(r)[:10]:
            ev = it.evento
            estrellas = "★" * ev.impacto + "☆" * (3 - ev.impacto)
            fecha = f"{ev.fecha:%a %d %H:%M}" if ev.fecha else "—"
            impl = _impl_evento(it.indicador.direccion if it.indicador else 1, ev.divisa)
            out.append(f"  {fecha}  {estrellas} [{ev.divisa}] {ev.titulo}  "
                       f"prev {ev.prevision_txt or '—'} / ant {ev.anterior_txt or '—'}  {c['d']}{impl}{c['r']}")
    if r.errores:
        out += ["", f"{c['d']}Avisos: " + " | ".join(r.errores[:6]) + c["r"]]
    out += ["", f"{c['d']}Herramienta de apoyo; no es asesoramiento financiero.{c['r']}"]
    return "\n".join(out)


def a_dict(r: Resultado) -> dict:
    def youtube_json() -> dict:
        info = r.info_youtube
        d = {}
        for a in (r.oro, r.btc):
            comp, diag = a.componentes.get("youtube"), r.youtube.get(a.activo)
            if comp is None or diag is None:
                continue
            d[a.activo.lower()] = {
                "puntuacion": round(comp.puntuacion, 4) if comp.senales else None,
                "videos": diag.videos, "pct_alcista": round(diag.pct_alcista, 3),
                "pct_bajista": round(diag.pct_bajista, 3),
                "variacion_3d": None if diag.variacion_3d is None else round(diag.variacion_3d, 4),
                "avisos": diag.avisos,
                "top_videos": [{"titulo": s.descripcion, "valor": round(s.valor, 3), "peso": round(s.peso, 3),
                                "origen": s.tipo, **s.extra} for s in comp.senales[:15]],
            }
        if info is not None:
            d["canales_nuevos"] = info.canales_nuevos
            d["suscripciones"] = info.suscripciones
            d["canales_seguidos"] = info.canales_seguidos
        return d

    def lectura(a: LecturaActivo) -> dict:
        return {
            "puntuacion": round(a.puntuacion, 4), "sesgo": a.sesgo,
            "contribuciones": {k: round(v, 4) for k, v in a.contribuciones.items()},
            "senales": {n: [{"descripcion": s.descripcion, "valor": round(s.valor, 3),
                             "peso": round(s.peso, 3), "tipo": s.tipo} for s in comp.senales]
                        for n, comp in a.componentes.items()},
        }
    return {
        "generado": r.generado.isoformat(),
        "usd": lectura(r.usd), "oro": lectura(r.oro), "btc": lectura(r.btc),
        "indice_sorpresas_usd": r.indice_sorpresas,
        "por_tipo": r.por_tipo, "divergencia": r.divergencia,
        "correlaciones": r.correlaciones,
        "agenda": [it.evento.a_dict() | {"relevancia": round(it.relevancia, 3)} for it in r.agenda],
        "youtube": youtube_json(),
        "errores": r.errores,
    }


def guardar_json(r: Resultado, ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(a_dict(r), ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------
def _e(t) -> str:
    return html.escape(str(t))


def _tarjeta(a: LecturaActivo) -> str:
    pct = (a.puntuacion + 1) * 50
    filas = "".join(
        f"<tr><td>{_e(_NOMBRES.get(k, k))}</td><td class='num {'pos' if v > 0 else 'neg' if v < 0 else ''}'>{v:+.2f}</td></tr>"
        for k, v in sorted(a.contribuciones.items(), key=lambda kv: -abs(kv[1])))
    tec = ""
    if a.tecnico:
        t = a.tecnico
        tec = (f"<p class='sub'>Precio {t.precio:,.2f} · SMA50 {t.sma50:,.2f} · SMA200 {t.sma200:,.2f} · "
               f"RSI {t.rsi14:.0f} · 20d {t.retorno20:+.1%}</p>")
    return f"""
<section class="card">
  <div class="head"><h2>{_e(a.activo)}</h2><span class="badge {a.sesgo.lower()}">{a.sesgo}</span></div>
  <div class="score">{a.puntuacion:+.2f}</div>
  <div class="gauge"><div class="mid"></div><div class="dot" style="left:{pct:.1f}%"></div></div>
  <div class="gl"><span>Bajista</span><span>Neutral</span><span>Alcista</span></div>
  {tec}
  <table>{filas}</table>
</section>"""


def _lista_senales(titulo: str, senales, n: int = 8) -> str:
    if not senales:
        return ""
    items = "".join(
        f"<li><span class='v {'pos' if s.valor > 0.05 else 'neg' if s.valor < -0.05 else ''}'>{s.valor:+.2f}</span>"
        f"{f'<span class=tag>{_e(s.tipo)}</span>' if s.tipo else ''} {_e(s.descripcion)}</li>"
        for s in senales[:n])
    return f"<section class='panel'><h3>{_e(titulo)}</h3><ul class='sig'>{items}</ul></section>"


def _panel_youtube(r: Resultado) -> str:
    bloques = []
    for a in (r.oro, r.btc):
        comp, diag = a.componentes.get("youtube"), r.youtube.get(a.activo)
        if not comp or not comp.senales or diag is None:
            continue
        avisos = "".join(f"<p class='aviso'>⚠ {_e(x)}</p>" for x in diag.avisos)
        items = ""
        for s in comp.senales[:8]:
            clase = "pos" if s.valor > 0.05 else "neg" if s.valor < -0.05 else ""
            motivo = f"<div class='sub'>{_e(s.extra['motivo'])}</div>" if s.extra.get("motivo") else ""
            items += (f"<li><span class='v {clase}'>{s.valor:+.2f}</span><span class=tag>{_e(s.tipo)}</span>"
                      f"<span class=tag>{_e(s.extra.get('metodo', ''))}</span> "
                      f"<a href='{_e(s.extra.get('enlace', ''))}' target='_blank' rel='noopener'>"
                      f"{_e(s.descripcion)}</a>{motivo}</li>")
        bloques.append(
            f"<section class='panel'><h3>YouTube · {_e(a.activo)} <span class='{'pos' if comp.puntuacion > 0 else 'neg'}'>"
            f"{comp.puntuacion:+.2f}</span></h3><p class='sub'>{diag.videos} vídeos con opinión · "
            f"{diag.pct_alcista:.0%} alcistas / {diag.pct_bajista:.0%} bajistas</p>{avisos}<ul class='sig'>{items}</ul></section>")
    info = r.info_youtube
    if info and info.canales_nuevos:
        filas = "".join(f"<li><span class='v'>{cn['apariciones']}</span> <a href='{_e(cn['enlace'])}' target='_blank' "
                        f"rel='noopener'>{_e(cn['nombre'])}</a></li>" for cn in info.canales_nuevos[:10])
        bloques.append(f"<section class='panel'><h3>Canales nuevos recomendados</h3><p class='sub'>Vídeos sobre oro/BTC "
                       f"encontrados en búsquedas recientes. Tú sigues {info.canales_seguidos} canales "
                       f"({info.suscripciones} suscripciones).</p><ul class='sig'>{filas}</ul></section>")
    return f"<div class='cols' style='margin-top:16px'>{''.join(bloques)}</div>" if bloques else ""


def html_reporte(r: Resultado, refresco_seg: int | None = None) -> str:
    pt = r.por_tipo.get("combinado", {})
    tipos = "".join(
        f"<div class='kpi'><div class='k'>{_e(t.capitalize())}</div>"
        f"<div class='val {'pos' if v > 0 else 'neg'}'>{v:+.2f}</div></div>" for t, v in pt.items())
    if r.indice_sorpresas is not None:
        tipos += (f"<div class='kpi'><div class='k'>Índice sorpresas USD</div>"
                  f"<div class='val {'pos' if r.indice_sorpresas > 0 else 'neg'}'>{r.indice_sorpresas:+.1f}</div></div>")
    for k, v in r.correlaciones.items():
        if v is not None:
            tipos += f"<div class='kpi'><div class='k'>Correl. {_e(k)} 60d</div><div class='val'>{v:+.2f}</div></div>"

    agenda = "".join(
        f"<tr><td>{it.evento.fecha:%a %d %b %H:%M}</td><td>{'★' * it.evento.impacto}</td>"
        f"<td>{_e(it.evento.divisa)}</td><td>{_e(it.evento.titulo)}</td>"
        f"<td class='num'>{_e(it.evento.prevision_txt or '—')}</td><td class='num'>{_e(it.evento.anterior_txt or '—')}</td>"
        f"<td class='sub'>{_e(_impl_evento(it.indicador.direccion if it.indicador else 1, it.evento.divisa))}</td></tr>"
        for it in _agenda_relevante(r)[:15] if it.evento.fecha)
    comp = r.usd.componentes
    paneles = (_lista_senales("Calendario: sorpresas recientes", comp["calendario"].senales)
               + _lista_senales("Macro (FRED): tendencias", comp["macro"].senales)
               + _lista_senales("Noticias USD", comp["noticias"].senales)
               + _lista_senales("Noticias oro", r.oro.componentes["noticias"].senales, 5)
               + _lista_senales("Noticias BTC", r.btc.componentes["noticias"].senales, 5))
    meta_refresco = f'<meta http-equiv="refresh" content="{refresco_seg}">' if refresco_seg else ""
    nota_refresco = (f" · Se actualiza automáticamente cada {refresco_seg // 60} min" if refresco_seg else "")
    avisos = f"<p class='sub'>Avisos: {_e(' | '.join(r.errores[:8]))}</p>" if r.errores else ""
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{meta_refresco}
<title>Sentimiento USD · Oro · BTC</title>
<style>
:root{{--bg:#f6f7f9;--card:#fff;--fg:#1b1f24;--mut:#68707a;--line:#e3e6ea;--pos:#0f8a5f;--neg:#c2410c;--neu:#a16207}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0f1216;--card:#171b21;--fg:#e8eaed;--mut:#9aa3ad;--line:#2a3038;--pos:#34d399;--neg:#fb923c;--neu:#facc15}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
main{{max-width:1180px;margin:0 auto;padding:24px 16px}}h1{{font-size:22px;margin:0 0 4px}}
.sub{{color:var(--mut);font-size:13px}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px;margin:18px 0}}
.card,.panel{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px}}
.head{{display:flex;justify-content:space-between;align-items:center}}h2{{margin:0;font-size:18px}}h3{{margin:0 0 8px;font-size:15px}}
.badge{{font-size:12px;font-weight:700;padding:3px 10px;border-radius:99px;border:1px solid}}
.alcista{{color:var(--pos)}}.bajista{{color:var(--neg)}}.neutral{{color:var(--neu)}}
.score{{font-size:34px;font-weight:700;margin:6px 0;font-variant-numeric:tabular-nums}}
.gauge{{position:relative;height:8px;border-radius:99px;background:linear-gradient(90deg,var(--neg),var(--line) 50%,var(--pos))}}
.gauge .mid{{position:absolute;left:50%;top:-3px;width:1px;height:14px;background:var(--mut)}}
.gauge .dot{{position:absolute;top:-5px;width:18px;height:18px;margin-left:-9px;border-radius:50%;background:var(--fg);border:3px solid var(--card)}}
.gl{{display:flex;justify-content:space-between;font-size:11px;color:var(--mut);margin-top:4px}}
table{{width:100%;border-collapse:collapse;margin-top:10px;font-size:13px}}td{{padding:4px 6px;border-top:1px solid var(--line)}}
.num{{text-align:right;font-variant-numeric:tabular-nums}}.pos{{color:var(--pos)}}.neg{{color:var(--neg)}}
.kpis{{display:flex;flex-wrap:wrap;gap:12px}}.kpi{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px;min-width:140px}}
.kpi .k{{font-size:12px;color:var(--mut)}}.kpi .val{{font-size:20px;font-weight:700}}
.diag{{background:var(--card);border-left:4px solid var(--neu);padding:12px 16px;border-radius:8px;margin:16px 0}}
.sig{{list-style:none;margin:0;padding:0}}.sig li{{padding:6px 0;border-top:1px solid var(--line);font-size:13px}}
.v{{display:inline-block;min-width:46px;font-weight:700;font-variant-numeric:tabular-nums}}
.tag{{font-size:11px;color:var(--mut);border:1px solid var(--line);border-radius:4px;padding:0 4px;margin-right:4px}}
.aviso{{background:var(--bg);border-left:3px solid var(--neu);padding:6px 10px;font-size:13px;margin:6px 0}}
a{{color:inherit}}.cols{{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:16px}}.scroll{{overflow-x:auto}}
</style></head><body><main>
<h1>Escáner de sentimiento · USD → Oro y Bitcoin</h1>
<div class="sub">Generado <time id="gen" datetime="{r.generado.isoformat()}">{r.generado:%Y-%m-%d %H:%M} UTC</time>{nota_refresco} · Puntuación de −1 (muy bajista) a +1 (muy alcista)</div>
<div class="grid">{_tarjeta(r.usd)}{_tarjeta(r.oro)}{_tarjeta(r.btc)}</div>
<div class="kpis">{tipos}</div>
<div class="diag"><b>Diagnóstico anticipados vs rezagados:</b> {_e(r.divergencia)}</div>
<section class="panel scroll"><h3>Próximos eventos de riesgo</h3>
<table><tr class="sub"><td>Fecha (UTC)</td><td>Imp.</td><td>Div.</td><td>Evento</td><td class="num">Previsión</td><td class="num">Anterior</td><td>Implicación</td></tr>{agenda}</table></section>
<div class="cols" style="margin-top:16px">{paneles}</div>
{_panel_youtube(r)}
{avisos}
<p class="sub">Herramienta de apoyo al análisis; no constituye asesoramiento financiero. Umbral de sesgo ±{config.UMBRAL_SESGO}.</p>
</main>
<script>
// Muestra la hora de generación en la zona horaria del visitante
try {{ const t = document.getElementById("gen");
  t.textContent = new Date(t.getAttribute("datetime")).toLocaleString("es-ES",
    {{dateStyle: "medium", timeStyle: "short"}}); }} catch (e) {{}}
</script></body></html>"""


def guardar_html(r: Resultado, ruta: Path, refresco_seg: int | None = None) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(html_reporte(r, refresco_seg), encoding="utf-8")
