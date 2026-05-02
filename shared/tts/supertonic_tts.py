"""Supertonic TTS wrapper (Korean, on-device).

- 글로벌 TTS 인스턴스 싱글톤 (모델 첫 호출 시 ~305MB 다운로드)
- 씬 단위 합성 + 병합
- voice_preset 포맷: "supertonic:<voice_name>" (예: "supertonic:M2")
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

_tts = None
_style_cache: dict[str, object] = {}

# Supertonic 한국어 모델이 거부하는 특수 문자 치환표.
# 렌더·자막엔 원문 유지, TTS 합성 시점에만 치환.
_TTS_CHAR_REPLACE = {
    "·": ", ",   # 가운뎃점: 한국어 병렬열거 → 쉼표
    "∙": ", ",
    "•": ", ",
    "·": ", ",
    "~": "에서 ",
    "～": "에서 ",
    "ㆍ": ", ",
}


def _sanitize_for_tts(text: str) -> str:
    out = text
    for src, dst in _TTS_CHAR_REPLACE.items():
        out = out.replace(src, dst)
    return out


def _parse_voice(voice_preset: str) -> str:
    if ":" in voice_preset:
        return voice_preset.split(":", 1)[1]
    return voice_preset


def _get_tts():
    global _tts
    if _tts is None:
        from supertonic import TTS
        _tts = TTS(auto_download=True)
    return _tts


def _get_style(voice_name: str):
    if voice_name not in _style_cache:
        tts = _get_tts()
        _style_cache[voice_name] = tts.get_voice_style(voice_name=voice_name)
    return _style_cache[voice_name]


def synthesize_scene(
    text: str,
    voice_preset: str,
    out_path: Path,
    lang: str = "ko",
    speed: float = 1.0,
    total_steps: int = 5,
) -> float:
    """단일 텍스트 → wav. duration (seconds) 반환."""
    voice_name = _parse_voice(voice_preset)
    tts = _get_tts()
    style = _get_style(voice_name)
    clean = _sanitize_for_tts(text)
    wav, _dur = tts.synthesize(
        clean, voice_style=style, lang=lang, speed=speed, total_steps=total_steps
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tts.save_audio(wav, str(out_path))
    info = sf.info(str(out_path))
    return float(info.duration)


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
    """씬 배열 → per-scene WAV + 전체 concat WAV + 타이밍 메타."""
    out_dir.mkdir(parents=True, exist_ok=True)
    scenes_dir = out_dir / f"{track_name}_scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)

    per_scene: list[dict] = []
    arrays: list[np.ndarray] = []
    samplerate = 44100  # supertonic default

    for i, text in enumerate(texts):
        scene_wav = scenes_dir / f"{i:03d}.wav"
        synthesize_scene(
            text, voice_preset, scene_wav, lang=lang, speed=speed, total_steps=total_steps
        )
        data, samplerate = sf.read(str(scene_wav), always_2d=False)
        dur = len(data) / samplerate
        per_scene.append({
            "index": i,
            "text": text,
            "path": str(scene_wav.relative_to(out_dir.parent.parent if out_dir.is_absolute() else Path("."))) if False else str(scene_wav),
            "duration_sec": round(dur, 3),
            "start_sec": 0.0,  # filled after concat
        })
        arrays.append(data)

    # concat with silence gaps
    silence = np.zeros(int(silence_sec * samplerate), dtype=arrays[0].dtype)
    parts: list[np.ndarray] = []
    cursor = 0.0
    for i, a in enumerate(arrays):
        per_scene[i]["start_sec"] = round(cursor, 3)
        parts.append(a)
        cursor += per_scene[i]["duration_sec"]
        if i < len(arrays) - 1:
            parts.append(silence)
            cursor += silence_sec

    full = np.concatenate(parts)
    full_path = out_dir / f"{track_name}.wav"
    sf.write(str(full_path), full, samplerate)

    return {
        "track": track_name,
        "voice_preset": voice_preset,
        "lang": lang,
        "full_audio_path": str(full_path),
        "total_duration_sec": round(cursor, 3),
        "samplerate": samplerate,
        "silence_gap_sec": silence_sec,
        "scenes": per_scene,
    }
