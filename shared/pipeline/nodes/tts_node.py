"""Step 3 (blueprint Step 4): TTSNode — 스크립트 씬들을 Supertonic 으로 합성.

출력: logs/.../03_audio/<track>.wav + 03_audio.json (타이밍 메타).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml
from rich.console import Console

from ...schemas import ContentBundle, VideoScript
from ...tts import synthesize_track

REPO_ROOT = Path(__file__).resolve().parents[3]
console = Console()


def _load_site_cfg(site_slug: str) -> dict:
    path = REPO_ROOT / "sites" / site_slug / "site.yaml"
    return yaml.safe_load(path.read_text())


def _pick_voice(site: dict, run_id: str, bundle_preset: str | None) -> str:
    # 우선순위: bundle 명시값 > site.voice_presets 로테이션 > site.voice_preset > 기본 M2
    if bundle_preset:
        return bundle_preset
    presets = site.get("voice_presets")
    if isinstance(presets, list) and presets:
        idx = int(hashlib.md5(run_id.encode()).hexdigest(), 16) % len(presets)
        return presets[idx]
    return site.get("voice_preset", "supertonic:M2")


def run(bundle: ContentBundle, script: VideoScript, run_dir: Path) -> dict:
    site = _load_site_cfg(bundle.site_slug)
    voice_preset = _pick_voice(site, run_dir.name, bundle.voice_preset)
    speech_speed = float(site.get("speech_speed", 1.0))
    tts_steps = int(site.get("tts_steps", 5))
    console.print(f"  [dim]voice={voice_preset}, speed={speech_speed}, steps={tts_steps}[/dim]")

    audio_dir = run_dir / "03_audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    result: dict = {"voice_preset": voice_preset, "tracks": {"long": None, "shorts": []}}

    # 롱폼 1개
    console.print(f"  [cyan]→ TTS[/cyan] long: {len(script.long.scenes)} scenes")
    texts = [s.text for s in script.long.scenes]
    meta = synthesize_track(
        texts=texts,
        voice_preset=voice_preset,
        out_dir=audio_dir,
        track_name="long",
        silence_sec=0.35,
        speed=speech_speed,
        total_steps=tts_steps,
    )
    result["tracks"]["long"] = meta
    console.print(f"    ✓ {meta['total_duration_sec']}s → {Path(meta['full_audio_path']).name}")

    # 숏폼 N개
    for i, short in enumerate(script.shorts):
        track_name = f"short_{i}"
        console.print(f"  [cyan]→ TTS[/cyan] {track_name}: {len(short.scenes)} scenes")
        texts = [s.text for s in short.scenes]
        meta = synthesize_track(
            texts=texts,
            voice_preset=voice_preset,
            out_dir=audio_dir,
            track_name=track_name,
            silence_sec=0.35,
            speed=speech_speed,
            total_steps=tts_steps,
        )
        result["tracks"]["shorts"].append(meta)
        console.print(f"    ✓ {meta['total_duration_sec']}s → {Path(meta['full_audio_path']).name}")

    meta_path = run_dir / "03_audio.json"
    meta_path.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result
