"""Vídeos de YouTube: tus suscripciones, canales fijos y canales nuevos descubiertos por búsqueda.

- Los vídeos recientes de cada canal se leen por RSS (gratis, sin cuota).
- Las suscripciones y las búsquedas usan la YouTube Data API v3 (con cuota diaria).
- Las transcripciones se descargan con `youtube-transcript-api` (opcional) y se guardan en caché.
"""
from __future__ import annotations

import json
import os
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from .. import config
from ..utilidades import descargar

API = "https://www.googleapis.com/youtube/v3"
TOKEN_URI = "https://oauth2.googleapis.com/token"
RSS = "https://www.youtube.com/feeds/videos.xml?channel_id={}"
_NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
       "media": "http://search.yahoo.com/mrss/"}

# Temas que interesan (para descartar vídeos de suscripciones que no hablan de mercados)
RE_TEMA = re.compile(
    r"\b(?:gold|xau\w*|oro|bullion|bitcoin|btc\w*|cripto\w*|crypto\w*|d[oó]lar|dollar|dxy|usd|fed|"
    r"forex|trading|nfp|ipc|cpi|powell)\b", re.I)


class ErrorYouTube(Exception):
    pass


@dataclass
class Video:
    id: str
    canal_id: str
    canal: str
    titulo: str
    descripcion: str
    fecha: datetime | None
    origen: str                      # suscripcion | fijo | descubierto
    vistas: int = 0
    transcripcion: str = ""

    @property
    def enlace(self) -> str:
        return f"https://www.youtube.com/watch?v={self.id}"


@dataclass
class InfoYouTube:
    """Lo que el informe necesita además de los vídeos."""
    suscripciones: int = 0
    canales_seguidos: int = 0
    canales_nuevos: list[dict] = field(default_factory=list)   # recomendados aún no seguidos
    transcripciones: int = 0


# ---------------------------------------------------------------------------
# Estado en disco (~/.cache/sentimiento_usd/youtube/)
# ---------------------------------------------------------------------------
def _ruta(nombre: str) -> Path:
    return config.DIRECTORIO_YOUTUBE / nombre


def _leer(nombre: str, defecto):
    try:
        return json.loads(_ruta(nombre).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defecto


def _escribir(nombre: str, datos) -> None:
    ruta = _ruta(nombre)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")


def _fresco(nombre: str, horas: float) -> bool:
    ruta = _ruta(nombre)
    return ruta.exists() and time.time() - ruta.stat().st_mtime < horas * 3600


# ---------------------------------------------------------------------------
# YouTube Data API
# ---------------------------------------------------------------------------
def _token_oauth() -> str | None:
    refresh = os.environ.get("YT_REFRESH_TOKEN")
    if not refresh:
        return None
    r = requests.post(TOKEN_URI, timeout=(6, 20), data={
        "client_id": os.environ.get("YT_CLIENT_ID", ""),
        "client_secret": os.environ.get("YT_CLIENT_SECRET", ""),
        "refresh_token": refresh, "grant_type": "refresh_token"})
    if r.status_code >= 400:
        raise ErrorYouTube(f"OAuth: HTTP {r.status_code} ({r.json().get('error', '')}). "
                           "Si la app de Google Cloud está en modo 'Prueba', el token caduca a los 7 días.")
    return r.json()["access_token"]


def _api(recurso: str, params: dict, token: str | None = None) -> dict:
    cabeceras = {}
    params = dict(params)
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    elif os.environ.get("YT_API_KEY"):
        params["key"] = os.environ["YT_API_KEY"]
    else:
        raise ErrorYouTube("falta YT_API_KEY")
    r = requests.get(f"{API}/{recurso}", params=params, headers=cabeceras, timeout=(6, 20))
    if r.status_code >= 400:
        # No se incluye la URL: llevaría la clave dentro y acabaría en los logs/informe
        try:
            motivo = r.json()["error"]["errors"][0]["reason"]
        except (ValueError, KeyError, IndexError):
            motivo = r.reason
        raise ErrorYouTube(f"{recurso}: HTTP {r.status_code} ({motivo})")
    return r.json()


def suscripciones() -> dict[str, str]:
    """{canal_id: nombre} de tus suscripciones (se refresca una vez al día)."""
    if _fresco("suscripciones.json", 24):
        return _leer("suscripciones.json", {})
    token = _token_oauth()
    params = {"part": "snippet", "maxResults": 50, "order": "relevance"}
    if token:
        params["mine"] = "true"
    elif os.environ.get("YT_CANAL_ID") and os.environ.get("YT_API_KEY"):
        params["channelId"] = os.environ["YT_CANAL_ID"]
    else:
        return {}
    canales, pagina = {}, None
    while len(canales) < config.YOUTUBE_MAX_SUSCRIPCIONES:
        r = _api("subscriptions", params | ({"pageToken": pagina} if pagina else {}), token)
        for it in r.get("items", []):
            sn = it["snippet"]
            canales[sn["resourceId"]["channelId"]] = sn.get("title", "")
        pagina = r.get("nextPageToken")
        if not pagina:
            break
    _escribir("suscripciones.json", canales)
    return canales


def buscar(consultas: list[str], ahora: datetime) -> list[Video]:
    """Vídeos recientes que responden a las búsquedas (cada consulta = 100 unidades de cuota)."""
    if _fresco("busqueda.json", config.YOUTUBE_HORAS_BUSQUEDA):
        return [_video_de_dict(d) for d in _leer("busqueda.json", [])]
    if not os.environ.get("YT_API_KEY"):
        return []
    desde = (ahora - timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    videos: dict[str, Video] = {}
    for q in consultas:
        r = _api("search", {"part": "snippet", "q": q, "type": "video", "order": "date",
                            "publishedAfter": desde, "maxResults": 25})
        for it in r.get("items", []):
            sn = it["snippet"]
            vid = it["id"]["videoId"]
            videos[vid] = Video(vid, sn["channelId"], sn.get("channelTitle", ""), sn.get("title", ""),
                                sn.get("description", ""), _fecha(sn.get("publishedAt")), "descubierto")
    lista = list(videos.values())
    _escribir("busqueda.json", [_video_a_dict(v) for v in lista])
    _registrar_descubiertos(lista, ahora)
    return lista


def _registrar_descubiertos(videos: list[Video], ahora: datetime) -> None:
    """Cuenta en cuántos vídeos distintos aparece cada canal encontrado en las búsquedas."""
    reg = _leer("canales_descubiertos.json", {})
    for v in videos:
        c = reg.setdefault(v.canal_id, {"nombre": v.canal, "videos": [], "primera_vez": ahora.isoformat()})
        c["nombre"] = v.canal or c["nombre"]
        if v.id not in c["videos"]:
            c["videos"] = (c["videos"] + [v.id])[-50:]
        c["ultima_vez"] = ahora.isoformat()
    _escribir("canales_descubiertos.json", reg)


def canales_descubiertos(excluir: set[str]) -> tuple[dict[str, str], list[dict]]:
    """(canales a seguir, ranking de canales recomendados que no sigues)."""
    reg = _leer("canales_descubiertos.json", {})
    ranking = sorted(
        ({"canal_id": k, "nombre": v["nombre"], "apariciones": len(v["videos"]),
          "primera_vez": v.get("primera_vez"), "enlace": f"https://www.youtube.com/channel/{k}"}
         for k, v in reg.items() if k not in excluir),
        key=lambda c: -c["apariciones"])
    seguir = {c["canal_id"]: c["nombre"] for c in ranking
              if c["apariciones"] >= config.YOUTUBE_MIN_APARICIONES}
    seguir = dict(list(seguir.items())[:config.YOUTUBE_MAX_CANALES_DESCUBIERTOS])
    return seguir, ranking[:15]


# ---------------------------------------------------------------------------
# RSS de un canal (gratis)
# ---------------------------------------------------------------------------
def parsear_rss(texto: str, origen: str) -> list[Video]:
    raiz = ET.fromstring(texto.encode("utf-8") if isinstance(texto, str) else texto)
    canal = raiz.findtext("a:title", "", _NS)
    videos = []
    for e in raiz.findall("a:entry", _NS):
        grupo = e.find("media:group", _NS)
        desc, vistas = "", 0
        if grupo is not None:
            desc = grupo.findtext("media:description", "", _NS)
            est = grupo.find("media:community/media:statistics", _NS)
            if est is not None:
                vistas = int(est.get("views", "0") or 0)
        videos.append(Video(
            id=e.findtext("yt:videoId", "", _NS), canal_id=e.findtext("yt:channelId", "", _NS),
            canal=e.findtext("a:author/a:name", canal, _NS), titulo=e.findtext("a:title", "", _NS),
            descripcion=desc, fecha=_fecha(e.findtext("a:published", None, _NS)), origen=origen,
            vistas=vistas))
    return videos


def videos_canal(canal_id: str, origen: str) -> list[Video]:
    return parsear_rss(descargar(RSS.format(canal_id), ttl_min=60), origen)


# ---------------------------------------------------------------------------
# Transcripciones
# ---------------------------------------------------------------------------
def transcripcion(video_id: str) -> str | None:
    """Texto del vídeo, de la caché o descargado. None si no se pudo (se reintentará)."""
    ruta = config.DIRECTORIO_YOUTUBE / "transcripciones" / f"{video_id}.txt"
    if ruta.exists():
        return ruta.read_text(encoding="utf-8")
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        from youtube_transcript_api._errors import NoTranscriptFound, TranscriptsDisabled
    except ImportError:
        return None
    try:
        partes = YouTubeTranscriptApi().fetch(video_id, languages=config.YOUTUBE_IDIOMAS_TRANSCRIPCION)
        texto = " ".join(p.text for p in partes)
    except (NoTranscriptFound, TranscriptsDisabled):
        texto = ""          # no tiene: se guarda vacío para no volver a intentarlo
    except Exception:  # noqa: BLE001  (bloqueo de IP, red...) -> se reintenta otro día
        return None
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    return texto


# ---------------------------------------------------------------------------
# Todo junto
# ---------------------------------------------------------------------------
def obtener(ahora: datetime | None = None, log=print) -> tuple[list[Video], InfoYouTube, list[str]]:
    ahora = ahora or datetime.now(timezone.utc)
    errores: list[str] = []
    info = InfoYouTube()

    try:
        subs = suscripciones()
    except (ErrorYouTube, requests.RequestException) as exc:
        subs = _leer("suscripciones.json", {})
        errores.append(f"YouTube suscripciones: {exc}")
    info.suscripciones = len(subs)

    try:
        encontrados = buscar(config.YOUTUBE_BUSQUEDAS, ahora)
    except (ErrorYouTube, requests.RequestException) as exc:
        encontrados = []
        errores.append(f"YouTube búsqueda: {exc}")

    seguidos = {c: ("suscripcion", n) for c, n in subs.items()}
    seguidos |= {c: ("fijo", n) for c, n in config.YOUTUBE_CANALES.items() if c not in seguidos}
    nuevos, info.canales_nuevos = canales_descubiertos(set(seguidos))
    seguidos |= {c: ("descubierto", n) for c, n in nuevos.items() if c not in seguidos}
    info.canales_seguidos = len(seguidos)

    def leer(item):
        canal_id, (origen, _) = item
        try:
            return videos_canal(canal_id, origen), None
        except Exception as exc:  # noqa: BLE001
            return [], f"RSS {canal_id}: {exc}"

    videos: dict[str, Video] = {}
    fallos = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        for lista, err in pool.map(leer, seguidos.items()):
            fallos += err is not None
            for v in lista:
                videos.setdefault(v.id, v)
    if fallos:
        errores.append(f"YouTube RSS: {fallos}/{len(seguidos)} canales sin respuesta")
    for v in encontrados:
        videos.setdefault(v.id, v)

    limite = ahora - timedelta(days=config.YOUTUBE_DIAS)
    relevantes = [v for v in videos.values()
                  if (v.fecha is None or v.fecha >= limite) and RE_TEMA.search(f"{v.titulo} {v.descripcion}")]
    relevantes.sort(key=lambda v: v.fecha or limite, reverse=True)

    nuevas = 0
    for v in relevantes:
        ruta = config.DIRECTORIO_YOUTUBE / "transcripciones" / f"{v.id}.txt"
        if not ruta.exists():
            if nuevas >= config.YOUTUBE_MAX_TRANSCRIPCIONES:
                continue
            nuevas += 1
        texto = transcripcion(v.id)
        if texto:
            v.transcripcion = texto
            info.transcripciones += 1

    log(f"  {'✓' if relevantes else '✗'} YouTube: {len(relevantes)} vídeos sobre oro/BTC/USD de "
        f"{info.canales_seguidos} canales ({info.suscripciones} suscripciones), "
        f"{info.transcripciones} con transcripción")
    return relevantes, info, errores


def _fecha(txt: str | None) -> datetime | None:
    if not txt:
        return None
    try:
        return datetime.fromisoformat(txt.replace("Z", "+00:00"))
    except ValueError:
        return None


def _video_a_dict(v: Video) -> dict:
    d = asdict(v)
    d["fecha"] = v.fecha.isoformat() if v.fecha else None
    d.pop("transcripcion")
    return d


def _video_de_dict(d: dict) -> Video:
    return Video(**{**d, "fecha": _fecha(d.get("fecha"))})
