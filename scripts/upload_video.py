"""YouTube 업로드 CLI 래퍼.

입력
- logs/.../01_script.json (필수)
- logs/.../00_content_bundle.json (필수 — title/tags/blog_post_url)
- logs/.../06_render/shorts.mp4 또는 longform.mp4 (필수)
- sites/<slug>/site.yaml (카테고리·언어·채널 설정)
- sites/<slug>/secrets/oauth_client.json, token.json

출력
- logs/.../09_publish_result.json

모드
- draft    : 즉시 unlisted 업로드 (기본)
- schedule : private + publishAt (KST hh:mm → UTC)
- publish  : 즉시 public (주의)
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import typer
import yaml
from rich.console import Console

from shared.publisher import build_metadata, upload_video  # noqa: E402

app = typer.Typer(add_completion=False)
console = Console()


def _site_config(site_slug: str) -> dict:
    path = REPO_ROOT / "sites" / site_slug / "site.yaml"
    with path.open() as f:
        return yaml.safe_load(f)


def _infer_site_slug(script: Path) -> str:
    # logs/<date>/<slug>/<run_id>/01_script.json
    return script.parent.parent.name


def _next_kst_publish_iso(hhmm: str) -> str:
    """KST hh:mm → 다음 도래 시각을 UTC ISO8601 (Z) 로 변환."""
    hh, mm = (int(x) for x in hhmm.split(":"))
    kst = timezone(timedelta(hours=9))
    now_kst = datetime.now(kst)
    target_kst = now_kst.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if target_kst <= now_kst:
        target_kst = target_kst + timedelta(days=1)
    return target_kst.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@app.command()
def main(
    script: Path = typer.Option(..., "--script", help="01_script.json 경로"),
    video: Path = typer.Option(..., "--video", help="업로드할 mp4 경로"),
    variant: str = typer.Option(..., "--variant", help="long | short"),
    bundle: Path = typer.Option(None, "--bundle", help="00_content_bundle.json (기본: script 옆)"),
    site: str = typer.Option(None, "--site", help="사이트 slug (기본: 경로에서 추론)"),
    mode: str = typer.Option("draft", "--mode", help="draft | schedule | publish"),
    dry_run: bool = typer.Option(False, "--dry-run", help="메타데이터만 출력, 실제 업로드 안 함"),
) -> None:
    if variant not in ("long", "short"):
        raise typer.BadParameter("variant 는 long | short")
    if mode not in ("draft", "schedule", "publish"):
        raise typer.BadParameter("mode 는 draft | schedule | publish")
    if not script.exists():
        raise typer.BadParameter(f"스크립트 없음: {script}")
    if not video.exists():
        raise typer.BadParameter(f"영상 없음: {video}")

    script_data = json.loads(script.read_text())
    if bundle is None:
        bundle = script.parent / "00_content_bundle.json"
    if not bundle.exists():
        raise typer.BadParameter(f"bundle 없음: {bundle}")
    bundle_data = json.loads(bundle.read_text())

    if site is None:
        site = _infer_site_slug(script)
    site_cfg = _site_config(site)
    yt_cfg = site_cfg["youtube"]

    track = script_data["long" if variant == "long" else "short"]
    metadata = build_metadata(
        bundle_title=bundle_data["title"],
        bundle_tags=bundle_data.get("tags", []),
        script_hook=track["hook"],
        script_body=track["body"],
        script_cta=track.get("cta", ""),
        blog_post_url=bundle_data.get("source_meta", {}).get("blog_post_url"),
        variant=variant,  # type: ignore[arg-type]
        category_id=int(yt_cfg.get("default_category_id", 27)),
        default_language=yt_cfg.get("default_language", "ko"),
    )

    snippet = metadata["snippet"]
    console.print(f"[cyan]▶ 모드:[/cyan] {mode}")
    console.print(f"[cyan]▶ 제목:[/cyan] {snippet['title']}")
    console.print(f"[cyan]▶ 태그:[/cyan] {snippet['tags']}")
    console.print(f"[cyan]▶ 카테고리:[/cyan] {snippet['categoryId']} / lang={snippet['defaultLanguage']}")
    console.print(f"[cyan]▶ 설명 (앞 200자):[/cyan]\n{snippet['description'][:200]}…\n")

    if dry_run:
        console.print("[yellow]--dry-run: 여기서 중단 (업로드 안 함)[/yellow]")
        return

    publish_at_iso = None
    if mode == "schedule":
        publish_at_iso = _next_kst_publish_iso(site_cfg.get("upload", {}).get("schedule_kst_time", "09:00"))
        console.print(f"[cyan]▶ 예약 발행:[/cyan] {publish_at_iso}")

    secrets = REPO_ROOT / "sites" / site / "secrets"
    result = upload_video(
        video_path=video,
        metadata=metadata,
        mode=mode,  # type: ignore[arg-type]
        oauth_client_path=secrets / "oauth_client.json",
        oauth_token_path=secrets / "token.json",
        publish_at_iso=publish_at_iso,
        made_for_kids=site_cfg.get("youtube", {}).get("made_for_kids", False),
    )

    console.print(f"\n[green]✓ 업로드 완료[/green]")
    console.print(f"  video_id : {result.video_id}")
    console.print(f"  privacy  : {result.privacy_status}")
    console.print(f"  url      : {result.url}")

    out = script.parent / "09_publish_result.json"
    existing = json.loads(out.read_text()) if out.exists() else {}
    existing[variant] = {
        "video_id": result.video_id,
        "url": result.url,
        "privacy_status": result.privacy_status,
        "publish_at": result.publish_at,
        "title": result.title,
        "mode": mode,
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }
    out.write_text(json.dumps(existing, ensure_ascii=False, indent=2))
    console.print(f"[green]✓ 결과 저장: {out}[/green]")


if __name__ == "__main__":
    app()
