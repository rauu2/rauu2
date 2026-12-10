"""Acceso a la YouTube Data API v3 (autenticación OAuth y llamadas que usa el bot)."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]
TOKEN_URI = "https://oauth2.googleapis.com/token"


@dataclass
class Comentario:
    id: str               # id del comentario principal
    hilo_id: str          # id del hilo (para responder)
    video_id: str
    autor: str
    autor_canal_id: str
    texto: str
    publicado: str        # ISO 8601
    respuestas_de_autores: list[str] = field(default_factory=list)  # canal_id de quienes respondieron


def credenciales(token_path: str | Path = "token.json"):
    """Credenciales desde variables de entorno (GitHub Actions) o desde token.json (uso local)."""
    from google.oauth2.credentials import Credentials

    refresh = os.environ.get("YT_REFRESH_TOKEN")
    if refresh:
        return Credentials(
            token=None,
            refresh_token=refresh,
            client_id=os.environ["YT_CLIENT_ID"],
            client_secret=os.environ["YT_CLIENT_SECRET"],
            token_uri=TOKEN_URI,
            scopes=SCOPES,
        )
    token_path = Path(token_path)
    if not token_path.exists():
        raise SystemExit(
            "No hay credenciales. Ejecuta primero:  python -m bot_youtube autorizar --secreto client_secret.json"
        )
    return Credentials.from_authorized_user_file(str(token_path), SCOPES)


def autorizar(secreto: str | Path, token_path: str | Path = "token.json") -> dict:
    """Abre el navegador para dar permiso al bot y guarda token.json. Devuelve los datos guardados."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    flujo = InstalledAppFlow.from_client_secrets_file(str(secreto), SCOPES)
    creds = flujo.run_local_server(port=0, prompt="consent", access_type="offline")
    datos = json.loads(creds.to_json())
    Path(token_path).write_text(json.dumps(datos, indent=2), encoding="utf-8")
    return datos


class ClienteYouTube:
    """Envoltorio mínimo sobre googleapiclient con las operaciones que necesita el bot."""

    def __init__(self, creds):
        from googleapiclient.discovery import build

        self.yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        self._canal = None

    def mi_canal(self) -> dict:
        if self._canal is None:
            r = self.yt.channels().list(part="id,snippet", mine=True).execute()
            if not r.get("items"):
                raise SystemExit("La cuenta autorizada no tiene canal de YouTube.")
            item = r["items"][0]
            self._canal = {"id": item["id"], "nombre": item["snippet"]["title"]}
        return self._canal

    def comentarios_recientes(self, maximo: int = 100) -> list[Comentario]:
        """Comentarios principales más recientes de todos los vídeos del canal (1 unidad de cuota por página)."""
        canal_id = self.mi_canal()["id"]
        salida: list[Comentario] = []
        token = None
        while len(salida) < maximo:
            r = self.yt.commentThreads().list(
                part="snippet,replies",
                allThreadsRelatedToChannelId=canal_id,
                order="time",
                maxResults=min(100, maximo - len(salida)),
                textFormat="plainText",
                pageToken=token,
            ).execute()
            for hilo in r.get("items", []):
                salida.append(_a_comentario(hilo))
            token = r.get("nextPageToken")
            if not token:
                break
        return salida

    def responder(self, hilo_id: str, texto: str) -> None:
        """Publica una respuesta (50 unidades de cuota)."""
        self.yt.comments().insert(
            part="snippet", body={"snippet": {"parentId": hilo_id, "textOriginal": texto}}
        ).execute()

    def moderar(self, comentario_id: str, estado: str, banear: bool = False) -> None:
        """estado: 'heldForReview' (oculto, pendiente de revisión) o 'rejected' (eliminado). 50 unidades."""
        self.yt.comments().setModerationStatus(
            id=comentario_id, moderationStatus=estado, banAuthor=banear and estado == "rejected"
        ).execute()


def _a_comentario(hilo: dict) -> Comentario:
    sn = hilo["snippet"]
    top = sn["topLevelComment"]
    tsn = top["snippet"]
    respuestas = [
        r["snippet"].get("authorChannelId", {}).get("value", "")
        for r in hilo.get("replies", {}).get("comments", [])
    ]
    return Comentario(
        id=top["id"],
        hilo_id=hilo["id"],
        video_id=sn.get("videoId") or tsn.get("videoId", ""),
        autor=tsn.get("authorDisplayName", ""),
        autor_canal_id=tsn.get("authorChannelId", {}).get("value", ""),
        texto=tsn.get("textOriginal") or tsn.get("textDisplay", ""),
        publicado=tsn.get("publishedAt", ""),
        respuestas_de_autores=respuestas,
    )
