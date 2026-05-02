"""Voicebox HTTP 클라이언트 (jamiepine/voicebox).

데스크톱 앱 (Tauri/Rust UI + Python FastAPI 백엔드) 이 localhost:17493 에서
REST 서비스를 제공. 앱이 실행 중이어야 호출 가능.

voice_preset 포맷: "voicebox:<profile_id>" (예: "voicebox:sohee")
엔드포인트:
- POST /generate  body {text, profile_id, language}
- GET  /profiles  (사용 가능한 프로필 리스트)

응답 형식은 문서가 명확치 않아 3가지 케이스 모두 지원:
1. Content-Type: audio/*  → 원본 바이트를 파일로 저장
2. JSON {audio_base64: "..."} → decode 후 저장
3. JSON {audio_url: "..."} → 추가 GET 으로 수신 후 저장
"""
from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import soundfile as sf

VOICEBOX_BASE_URL = os.environ.get("VOICEBOX_BASE_URL", "http://localhost:17493")
_TIMEOUT = 120.0


class VoiceboxError(Exception):
    pass


def _parse_voice(voice_preset: str) -> str:
    if ":" in voice_preset:
        return voice_preset.split(":", 1)[1]
    return voice_preset


def _ping() -> None:
    try:
        r = httpx.get(f"{VOICEBOX_BASE_URL}/profiles", timeout=3.0)
        r.raise_for_status()
    except Exception as e:
        raise VoiceboxError(
            f"Voicebox 앱 미실행 또는 unreachable ({VOICEBOX_BASE_URL}). "
            "Voicebox 데스크톱 앱을 실행하거나 `docker compose up` 후 재시도."
        ) from e


def _extract_audio(resp: httpx.Response, out_path: Path) -> None:
    ctype = resp.headers.get("content-type", "").lower()
    if ctype.startswith("audio/"):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(resp.content)
        return
    # JSON 응답
    try:
        data: dict[str, Any] = resp.json()
    except Exception as e:
        raise VoiceboxError(f"unexpected response ({ctype}): {resp.text[:200]}") from e

    if data.get("audio_base64"):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(base64.b64decode(data["audio_base64"]))
        return
    if data.get("audio_url"):
        audio_resp = httpx.get(data["audio_url"], timeout=_TIMEOUT)
        audio_resp.raise_for_status()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(audio_resp.content)
        return
    raise VoiceboxError(f"응답에 audio 필드 없음: {str(data)[:200]}")


def synthesize_scene(
    text: str,
    voice_preset: str,
    out_path: Path,
    lang: str = "ko",
    speed: float = 1.0,
    total_steps: int = 5,
) -> float:
    """Supertonic 인터페이스 호환. speed/total_steps 는 현재 Voicebox 에서 미사용."""
    _ = speed, total_steps
    _ping()
    profile_id = _parse_voice(voice_preset)
    body = {"text": text, "profile_id": profile_id, "language": lang}
    resp = httpx.post(f"{VOICEBOX_BASE_URL}/generate", json=body, timeout=_TIMEOUT)
    resp.raise_for_status()
    _extract_audio(resp, out_path)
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
    """씬 배열 → per-scene WAV + 전체 concat + 타이밍 메타.
    supertonic_tts.synthesize_track 과 동일한 반환 스키마."""
    _ = total_steps
    out_dir.mkdir(parents=True, exist_ok=True)
    scenes_dir = out_dir / f"{track_name}_scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)

    per_scene: list[dict] = []
    arrays: list[np.ndarray] = []
    samplerate = 44100

    for i, text in enumerate(texts):
        scene_wav = scenes_dir / f"{i:03d}.wav"
        synthesize_scene(text, voice_preset, scene_wav, lang=lang, speed=speed)
        data, samplerate = sf.read(str(scene_wav), always_2d=False)
        dur = len(data) / samplerate
        per_scene.append({
            "index": i,
            "text": text,
            "path": str(scene_wav),
            "duration_sec": round(dur, 3),
            "start_sec": 0.0,
        })
        arrays.append(data)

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
