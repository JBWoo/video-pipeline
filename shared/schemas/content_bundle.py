"""영상 파이프라인의 단일 진입 스키마.

모든 Source Adapter (BloggerAdapter 등) 는 이 스키마를 생성해야 한다.
파이프라인은 이 스키마 외 어떤 소스 정보도 모름.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

TargetPlatform = Literal["youtube_long", "youtube_shorts"]


class ContentBundle(BaseModel):
    """소스 불문 영상 파이프라인 입력 계약."""

    source_id: str = Field(..., description="고유 식별자. 예: 'blog:example-site:post-12345'")
    title: str
    body_md: str
    tags: list[str] = Field(default_factory=list)
    persona: str = Field(..., description="톤·화법 지시. site.yaml 에서 주입")
    target_platforms: list[TargetPlatform] = Field(default_factory=lambda: ["youtube_long", "youtube_shorts"])
    source_meta: dict = Field(default_factory=dict, description="어댑터별 원본 메타 (URL, 발행일 등)")
    voice_preset: str
    site_slug: str
