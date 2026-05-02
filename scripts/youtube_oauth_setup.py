"""YouTube Data API OAuth 초기 셋업.

사용자가 GCP Console에서 Desktop OAuth 클라이언트 JSON을 받아
sites/<slug>/secrets/oauth_client.json 에 두면, 이 스크립트가 브라우저를
열어 토큰을 받아 sites/<slug>/secrets/token.json 으로 저장한다.
검증을 위해 channels.list(mine=true)를 호출해 channel_id/title을 출력.
"""
from __future__ import annotations

import json
from pathlib import Path

import typer
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl",  # commentThreads.insert 에 필요
]

REPO_ROOT = Path(__file__).resolve().parent.parent

app = typer.Typer(add_completion=False)


def _site_secrets(slug: str) -> Path:
    path = REPO_ROOT / "sites" / slug / "secrets"
    if not path.exists():
        raise typer.BadParameter(f"사이트 secrets 폴더가 없음: {path}")
    return path


def _load_or_run_flow(client_path: Path, token_path: Path) -> Credentials:
    creds: Credentials | None = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_path.write_text(creds.to_json())
        return creds

    flow = InstalledAppFlow.from_client_secrets_file(str(client_path), SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    token_path.write_text(creds.to_json())
    return creds


@app.command()
def main(
    site: str = typer.Option(..., "--site", help="사이트 slug (예: example-site)"),
) -> None:
    secrets = _site_secrets(site)
    client_path = secrets / "oauth_client.json"
    token_path = secrets / "token.json"

    if not client_path.exists():
        raise typer.BadParameter(
            f"oauth_client.json 이 없음: {client_path}\n"
            "GCP Console → API 및 서비스 → 사용자 인증 정보 →\n"
            "OAuth 2.0 클라이언트 ID (Desktop) 생성 후 JSON 다운로드해 위 경로에 두세요."
        )

    creds = _load_or_run_flow(client_path, token_path)
    typer.echo(f"✓ 토큰 저장: {token_path}")

    yt = build("youtube", "v3", credentials=creds)
    resp = yt.channels().list(part="id,snippet,statistics", mine=True).execute()
    items = resp.get("items", [])
    if not items:
        typer.echo("⚠ 이 계정에 YouTube 채널이 없음. 채널 먼저 생성하세요.")
        raise typer.Exit(code=1)

    ch = items[0]
    channel_id = ch["id"]
    title = ch["snippet"]["title"]
    handle = ch["snippet"].get("customUrl", "")
    subs = ch["statistics"].get("subscriberCount", "?")

    typer.echo("\n[연결된 채널]")
    typer.echo(f"  channel_id : {channel_id}")
    typer.echo(f"  title      : {title}")
    typer.echo(f"  handle     : {handle}")
    typer.echo(f"  subscribers: {subs}")

    info_path = secrets / "channel_info.json"
    info_path.write_text(json.dumps(ch, ensure_ascii=False, indent=2))
    typer.echo(f"\n✓ 채널 정보 저장: {info_path}")
    typer.echo(f"→ site.yaml 의 youtube.channel_id 를 '{channel_id}' 로 갱신하세요.")


if __name__ == "__main__":
    app()
