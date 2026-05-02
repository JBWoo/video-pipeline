"""Discord webhook notifier — posts video pipeline events.

Shares DISCORD_BLOG_WEBHOOK_URL with blog/ pipeline (single channel).
Replaces manager-agent pollVideoDrafts polling.
"""
from __future__ import annotations

import os

import httpx

SITE_COLORS = {
    "example-site": 0xF4B400,
    "side": 0x57F287,
    "realestate": 0x5865F2,
    "health": 0xEB459E,
}

SITE_EMOJI = {
    "example-site": "💰",
    "side": "💼",
    "realestate": "🏢",
    "health": "🏥",
}


def _post_embed(embed: dict) -> bool:
    url = os.environ.get("DISCORD_BLOG_WEBHOOK_URL")
    if not url:
        return False
    try:
        r = httpx.post(url, json={"embeds": [embed]}, timeout=10)
        return r.status_code < 400
    except Exception:
        return False


def notify_video_publish(site_slug: str, run_id: str, mode: str,
                         long_video_id: str | None,
                         short_video_ids: list[str] | None,
                         title: str | None = None) -> bool:
    """Publish 성공 시 알림."""
    emoji = SITE_EMOJI.get(site_slug, "🎬")
    color = SITE_COLORS.get(site_slug, 0x2B2D31)
    short_video_ids = short_video_ids or []

    desc_lines = [f"**모드**: {mode}", f"**run_id**: `{run_id}`"]
    if long_video_id:
        long_url = f"https://youtu.be/{long_video_id}"
        desc_lines.append(f"[🎞️ 롱폼]({long_url})")
    for i, vid in enumerate(short_video_ids):
        short_url = f"https://www.youtube.com/shorts/{vid}"
        desc_lines.append(f"[📱 쇼츠 {i + 1}]({short_url})")

    n = (1 if long_video_id else 0) + len(short_video_ids)
    primary_url = (f"https://youtu.be/{long_video_id}" if long_video_id
                   else (f"https://www.youtube.com/shorts/{short_video_ids[0]}"
                         if short_video_ids else None))

    embed = {
        "title": f"{emoji} 🎬 [{site_slug}] {title or '영상 업로드'} ({n}편)",
        "description": "\n".join(desc_lines),
        "color": color,
    }
    if primary_url:
        embed["url"] = primary_url
    return _post_embed(embed)


def notify_video_escalated(site_slug: str, run_id: str,
                           critic_score: int | float | None,
                           critic_reasons: list[str] | None,
                           attempts: int | None = None) -> bool:
    """Critic 최종 reject (escalated) 시 알림."""
    emoji = SITE_EMOJI.get(site_slug, "🎬")
    desc_lines = [f"**run_id**: `{run_id}`"]
    if critic_score is not None:
        desc_lines.append(f"**Critic 점수**: {critic_score}/10")
    if attempts:
        desc_lines.append(f"**시도 횟수**: {attempts}")
    if critic_reasons:
        reasons_text = "\n".join(f"• {r}" for r in critic_reasons[:3])
        desc_lines.append(f"**사유**:\n{reasons_text}")

    embed = {
        "title": f"⚠️ {emoji} [{site_slug}] 영상 Critic reject (escalated)",
        "description": "\n".join(desc_lines),
        "color": 0xED4245,
    }
    return _post_embed(embed)


def notify_video_failed(site_slug: str, run_id: str, step: str, error: str) -> bool:
    """파이프라인 중간 실패 (TTS/Render/Publisher 등) 시 알림."""
    emoji = SITE_EMOJI.get(site_slug, "🎬")
    desc_lines = [
        f"**실패 단계**: {step}",
        f"**run_id**: `{run_id}`",
        f"**에러**: ```{(error or '')[:500]}```",
    ]
    embed = {
        "title": f"❌ {emoji} [{site_slug}] 영상 파이프라인 실패",
        "description": "\n".join(desc_lines),
        "color": 0xED4245,
    }
    return _post_embed(embed)
