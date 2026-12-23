"""Obtiene un refresh token de YouTube para leer tus suscripciones aunque sean privadas.

Uso (en tu PC, una sola vez):
    pip install google-auth-oauthlib
    python herramientas/youtube_autorizar.py ruta/a/client_secret.json

Se abre el navegador, eliges la cuenta del canal y aceptas. El script imprime los tres valores
que tienes que guardar como secretos del repositorio (YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN).
Solo pide permiso de LECTURA (youtube.readonly).
"""
import json
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.readonly"]


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    flujo = InstalledAppFlow.from_client_secrets_file(sys.argv[1], SCOPES)
    creds = flujo.run_local_server(port=0, prompt="consent", access_type="offline")
    datos = json.loads(creds.to_json())
    print("\nGuarda estos valores como secretos del repositorio (Settings → Secrets → Actions):\n")
    print(f"YT_CLIENT_ID={datos['client_id']}")
    print(f"YT_CLIENT_SECRET={datos['client_secret']}")
    print(f"YT_REFRESH_TOKEN={datos['refresh_token']}")
    print("\nNo los compartas ni los subas al repositorio.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
