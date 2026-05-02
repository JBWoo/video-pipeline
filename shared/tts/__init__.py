"""TTS 엔진 라우터 — voice_preset prefix 로 엔진 선택.

- "supertonic:<voice>"  → Supertonic-2 (로컬 라이브러리, 기본)
- "voicebox:<profile>"  → jamiepine/voicebox (localhost:17493 REST)

이후 "kokoro:<preset>" 등 추가 확장 가능.
"""
from __future__ import annotations

from pathlib import Path

from . import supertonic_tts, voicebox_tts


def _engine(voice_preset: str):
    if voice_preset.startswith("voicebox:"):
        return voicebox_tts
    return supertonic_tts


def synthesize_scene(
    text: str,
    voice_preset: str,
    out_path: Path,
    lang: str = "ko",
    speed: float = 1.0,
    total_steps: int = 5,
) -> float:
    return _engine(voice_preset).synthesize_scene(
        text=text,
        voice_preset=voice_preset,
        out_path=out_path,
        lang=lang,
        speed=speed,
        total_steps=total_steps,
    )


def synthesize_track(
    texts: list[str],
    voice_preset: str,
    out_dir: Path,
    track_name: str,
    silence_sec: float = 0.35,
    lang: str = "ko",
    speed: float = 1.0,
    total_steps: int = 5,
) -> dict:
    return _engine(voice_preset).synthesize_track(
        texts=texts,
        voice_preset=voice_preset,
        out_dir=out_dir,
        track_name=track_name,
        silence_sec=silence_sec,
        lang=lang,
        speed=speed,
        total_steps=total_steps,
    )


__all__ = ["synthesize_scene", "synthesize_track"]
