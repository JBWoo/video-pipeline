"""Step 6: Publisher — 렌더된 mp4 를 YouTube 에 업로드 (1 long + N shorts).

모드: draft (unlisted) | schedule (private + publishAt) | publish (public).
AI 공개 의무: containsSyntheticMedia=True 강제 (publisher/youtube.py 에서 고정).

쇼츠 시리즈 전략 (2026-04-25 pivot):
- 1 블로그 → 1 longform + 3 shorts (서로 다른 angle)
- 숏폼 업로드 후 longform URL 을 최상위 댓글로 게시 (고정은 Studio UI 수동)

업로드 후 부가 자동화 (2026-04-26):
- 썸네일: 05_hero.png 가 있으면 롱폼에 set (숏폼은 YouTube 자동 추출 사용)
- 자막: 03_audio.json scenes → SRT → captions.insert (롱폼·숏폼 모두)
- 챕터: 03_audio.json scenes → mm:ss 라인 description 삽입 (롱폼만)
- 재생목록: site.yaml 의 youtube.playlists.long / youtube.playlists.short 자동 추가

출력: logs/.../09_publish_result.json
{
  "long": {video_id, url, ...},
  "shorts": [{video_id, url, ...}, ...]
}
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

import yaml
from rich.console import Console

from ...publisher import (
    add_to_playlist,
    build_metadata,
    chapters_from_audio_scenes,
    post_top_level_comment,
    set_thumbnail,
    srt_from_audio_scenes,
    upload_caption,
    upload_video,
)
from ...schemas import ContentBundle, VideoScript

REPO_ROOT = Path(__file__).resolve().parents[3]
console = Console()


def _next_kst_publish_iso(hhmm: str, offset_minutes: int = 0) -> str:
    """KST hh:mm 다음 도래 시각 → UTC ISO8601. offset_minutes 로 차례대로 슬롯 분산."""
    hh, mm = (int(x) for x in hhmm.split(":"))
    kst = timezone(timedelta(hours=9))
    now_kst = datetime.now(kst)
    target = now_kst.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if target <= now_kst:
        target = target + timedelta(days=1)
    target = target + timedelta(minutes=offset_minutes)
    return target.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_audio_scenes(run_dir: Path, track_key: str) -> list[dict]:
    """03_audio.json 에서 해당 트랙(long / short_0 / short_1 / ...) 의 scenes 추출.

    스키마: tracks.long = dict, tracks.shorts = list[dict] 의 각 원소 track 필드로 매칭.
    """
    audio_json = run_dir / "03_audio.json"
    if not audio_json.exists():
        return []
    try:
        data = json.loads(audio_json.read_text())
        tracks = data.get("tracks", {})
        if track_key == "long":
            return tracks.get("long", {}).get("scenes") or []
        for item in tracks.get("shorts", []) or []:
            if item.get("track") == track_key:
                return item.get("scenes") or []
        return []
    except Exception:
        return []


def _post_upload_extras(
    *,
    video_id: str,
    track_key: str,
    variant: Literal["long", "short"],
    audio_scenes: list[dict],
    captions_dir: Path,
    thumbnail_path: Path | None,
    playlist_ids: list[str],
    oauth_client: Path,
    oauth_token: Path,
) -> dict:
    """업로드 후 부가 작업. 실패는 모두 무시(채널 정지 리스크 없음)하되 결과 로깅."""
    out: dict = {"thumbnail": None, "caption_id": None, "playlist_items": []}

    # 1. 썸네일 (롱폼만 — 숏폼은 9:16, 16:9 썸네일과 비율 안 맞음)
    if variant == "long" and thumbnail_path and thumbnail_path.exists():
        try:
            set_thumbnail(
                video_id=video_id,
                image_path=thumbnail_path,
                oauth_client_path=oauth_client,
                oauth_token_path=oauth_token,
            )
            out["thumbnail"] = str(thumbnail_path)
            console.print(f"    ✓ 썸네일 적용 ({thumbnail_path.name})")
        except Exception as e:
            console.print(f"    [yellow]⚠ 썸네일 실패 (무시): {e}[/yellow]")

    # 2. 자막 (SRT)
    if audio_scenes:
        try:
            captions_dir.mkdir(parents=True, exist_ok=True)
            srt_text = srt_from_audio_scenes(audio_scenes)
            srt_path = captions_dir / f"{track_key}.srt"
            srt_path.write_text(srt_text, encoding="utf-8")
            cap_id = upload_caption(
                video_id=video_id,
                srt_path=srt_path,
                language="ko",
                name="한국어",
                oauth_client_path=oauth_client,
                oauth_token_path=oauth_token,
            )
            out["caption_id"] = cap_id
            console.print(f"    ✓ 자막 업로드 {cap_id}")
        except Exception as e:
            console.print(f"    [yellow]⚠ 자막 실패 (무시): {e}[/yellow]")

    # 3. 재생목록
    for pid in playlist_ids:
        try:
            item_id = add_to_playlist(
                video_id=video_id,
                playlist_id=pid,
                oauth_client_path=oauth_client,
                oauth_token_path=oauth_token,
            )
            out["playlist_items"].append({"playlist_id": pid, "item_id": item_id})
            console.print(f"    ✓ 재생목록 추가 {pid}")
        except Exception as e:
            console.print(f"    [yellow]⚠ 재생목록 추가 실패 {pid} (무시): {e}[/yellow]")

    return out


def run(
    bundle: ContentBundle,
    script: VideoScript,
    rendered: dict,
    run_dir: Path,
    mode: Literal["draft", "schedule", "publish"] = "draft",
) -> dict:
    site_cfg = yaml.safe_load((REPO_ROOT / "sites" / bundle.site_slug / "site.yaml").read_text())
    yt_cfg = site_cfg["youtube"]
    secrets = REPO_ROOT / "sites" / bundle.site_slug / "secrets"
    oauth_client = secrets / "oauth_client.json"
    oauth_token = secrets / "token.json"
    channel_id = yt_cfg.get("channel_id")
    blog_post_url = bundle.source_meta.get("blog_post_url")

    category_id = int(yt_cfg.get("default_category_id", 27))
    default_language = yt_cfg.get("default_language", "ko")

    playlists_cfg = yt_cfg.get("playlists", {}) or {}
    long_playlist_ids: list[str] = list(playlists_cfg.get("long") or [])
    short_playlist_ids: list[str] = list(playlists_cfg.get("short") or [])

    captions_dir = run_dir / "09_captions"

    results: dict = {"shorts": []}

    # --- 롱폼 1개 먼저 업로드 (숏폼 댓글에서 링크 참조) ---
    long_path = rendered.get("long")
    long_url: str | None = None
    if long_path:
        track = script.long
        long_audio_scenes = _load_audio_scenes(run_dir, "long")
        chapters_block = chapters_from_audio_scenes(long_audio_scenes)
        metadata = build_metadata(
            bundle_title=bundle.title,
            bundle_tags=bundle.tags,
            script_hook=track.hook,
            script_body=track.body,
            script_cta=track.cta,
            blog_post_url=blog_post_url,
            variant="long",
            category_id=category_id,
            default_language=default_language,
            chapters_block=chapters_block,
        )
        upload_cfg = site_cfg.get("upload", {})
        long_kst = upload_cfg.get("long_publish_kst") or upload_cfg.get("schedule_kst_time", "09:00")
        publish_at_iso = (
            _next_kst_publish_iso(long_kst)
            if mode == "schedule"
            else None
        )
        console.print(f"  [cyan]→ upload[/cyan] long ({mode}): {metadata['snippet']['title'][:60]}")
        r = upload_video(
            video_path=Path(long_path),
            metadata=metadata,
            mode=mode,
            oauth_client_path=oauth_client,
            oauth_token_path=oauth_token,
            publish_at_iso=publish_at_iso,
            made_for_kids=yt_cfg.get("made_for_kids", False),
        )
        long_url = r.url

        hero_png = run_dir / "05_hero.png"
        extras = _post_upload_extras(
            video_id=r.video_id,
            track_key="long",
            variant="long",
            audio_scenes=long_audio_scenes,
            captions_dir=captions_dir,
            thumbnail_path=hero_png,
            playlist_ids=long_playlist_ids,
            oauth_client=oauth_client,
            oauth_token=oauth_token,
        )

        results["long"] = {
            "video_id": r.video_id,
            "url": r.url,
            "privacy_status": r.privacy_status,
            "publish_at": r.publish_at,
            "title": r.title,
            "mode": mode,
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
            "chapters_applied": bool(chapters_block),
            **extras,
        }
        console.print(f"    ✓ {r.url}")

    # --- 숏폼 N개 업로드 ---
    short_paths: list[str] = rendered.get("shorts") or []
    for i, short_path in enumerate(short_paths):
        if i >= len(script.shorts):
            console.print(f"  [yellow]⚠ shorts[{i}] 렌더 파일 있으나 스크립트 없음 — 스킵[/yellow]")
            continue
        track = script.shorts[i]
        short_audio_scenes = _load_audio_scenes(run_dir, f"short_{i}")
        metadata = build_metadata(
            bundle_title=bundle.title,
            bundle_tags=bundle.tags,
            script_hook=track.hook,
            script_body=track.body,
            script_cta=track.cta,
            blog_post_url=blog_post_url,
            variant="short",
            category_id=category_id,
            default_language=default_language,
            chapters_block=None,  # 숏폼은 챕터 불필요
        )
        publish_at_iso = (
            # 같은 날 여러 숏폼이면 30분씩 간격 두고 예약 (i=0 부터 시작 → 19:00/19:30/20:00)
            _next_kst_publish_iso(
                site_cfg.get("upload", {}).get("short_publish_kst")
                or site_cfg.get("upload", {}).get("schedule_kst_time", "19:00"),
                offset_minutes=30 * i,
            )
            if mode == "schedule"
            else None
        )
        console.print(f"  [cyan]→ upload[/cyan] short_{i} ({mode}): {metadata['snippet']['title'][:60]}")
        r = upload_video(
            video_path=Path(short_path),
            metadata=metadata,
            mode=mode,
            oauth_client_path=oauth_client,
            oauth_token_path=oauth_token,
            publish_at_iso=publish_at_iso,
            made_for_kids=yt_cfg.get("made_for_kids", False),
        )

        extras = _post_upload_extras(
            video_id=r.video_id,
            track_key=f"short_{i}",
            variant="short",
            audio_scenes=short_audio_scenes,
            captions_dir=captions_dir,
            thumbnail_path=None,
            playlist_ids=short_playlist_ids,
            oauth_client=oauth_client,
            oauth_token=oauth_token,
        )

        # 고정 댓글 (B) — longform URL 안내
        comment_id = None
        if long_url and channel_id:
            try:
                comment_text = (
                    f"더 자세한 내용은 롱폼 영상에서 확인하세요.\n"
                    f"{long_url}\n\n"
                    "여러분 상황은 어떠신가요? 댓글로 공유해주세요."
                )
                comment_id = post_top_level_comment(
                    video_id=r.video_id,
                    channel_id=channel_id,
                    text=comment_text,
                    oauth_client_path=oauth_client,
                    oauth_token_path=oauth_token,
                )
                console.print(f"    ✓ 댓글 작성 {comment_id}")
            except Exception as e:
                console.print(f"    [yellow]⚠ 댓글 실패 (무시): {e}[/yellow]")

        results["shorts"].append({
            "video_id": r.video_id,
            "url": r.url,
            "privacy_status": r.privacy_status,
            "publish_at": r.publish_at,
            "title": r.title,
            "mode": mode,
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
            "comment_id": comment_id,
            "index": i,
            **extras,
        })
        console.print(f"    ✓ {r.url}")

    out_path = run_dir / "09_publish_result.json"
    existing = json.loads(out_path.read_text()) if out_path.exists() else {}
    existing.update(results)
    out_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2))
    return results
