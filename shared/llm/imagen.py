"""Gemini 2.5 Flash Image (Nano Banana) 클라이언트.

$0.039 / image. 한 영상 당 1장 (롱+숏 공용) 을 hero 배경으로 사용.
GOOGLE_API_KEY 재사용 (ScriptWriter 와 동일).
"""
from __future__ import annotations

import os
from pathlib import Path

from google import genai
from google.genai import types


class ImagenError(Exception):
    pass


_client: genai.Client | None = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        key = os.environ.get("GOOGLE_API_KEY")
        if not key:
            raise ImagenError("GOOGLE_API_KEY not set")
        _client = genai.Client(api_key=key)
    return _client


def generate_image(
    prompt: str,
    out_path: Path,
    model: str = "gemini-2.5-flash-image",
    aspect_ratio: str = "16:9",
) -> Path:
    """프롬프트로 이미지 생성 → PNG 저장. 반환 경로는 실제 저장된 파일."""
    client = _get_client()
    resp = client.models.generate_content(
        model=model,
        contents=[prompt],
        config=types.GenerateContentConfig(
            response_modalities=["IMAGE"],
            image_config=types.ImageConfig(aspect_ratio=aspect_ratio),
        ),
    )

    for candidate in resp.candidates or []:
        for part in (candidate.content.parts or []):
            inline = getattr(part, "inline_data", None)
            if inline and inline.data:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_bytes(inline.data)
                return out_path

    raise ImagenError(
        f"응답에 이미지 없음. 텍스트만 반환됨: {(resp.text or '')[:200]}"
    )
