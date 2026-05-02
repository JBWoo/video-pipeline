"""Remotion 렌더 래퍼.

입력:
- logs/.../01_script.json   : VideoScript (필수)
- logs/.../03_audio.json    : TTS 타이밍 (선택 — 있으면 씬 duration + narration 주입)

출력:
- logs/.../06_render/shorts.mp4 / longform.mp4
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import typer
from rich.console import Console

REPO_ROOT = Path(__file__).resolve().parent.parent
REMOTION_DIR = REPO_ROOT / "shared" / "remotion"
REMOTION_PUBLIC = REMOTION_DIR / "public"
TMP_AUDIO_DIR = REMOTION_PUBLIC / "tmp_narration"

app = typer.Typer(add_completion=False)
console = Console()

DEFAULT_SEC_PER_SCENE = {
    "Shorts9x16": 5,
    "LongForm16x9": 8,
}


def _variant(composition: str) -> str:
    return "short" if composition == "Shorts9x16" else "long"


def _resolve_track(script_json: dict, audio_meta: dict | None, composition: str, shorts_index: int):
    """스크립트 + 오디오 메타에서 해당 트랙 dict 를 반환."""
    if composition == "LongForm16x9":
        return script_json["long"], (audio_meta["tracks"]["long"] if audio_meta else None)
    # Shorts9x16 — shorts 리스트에서 index
    if "shorts" in script_json:
        track = script_json["shorts"][shorts_index]
    else:
        # 레거시 호환 (script.short)
        track = script_json["short"]
    if audio_meta:
        audio_tracks = audio_meta["tracks"]
        if isinstance(audio_tracks.get("shorts"), list):
            audio_track = audio_tracks["shorts"][shorts_index]
        else:
            audio_track = audio_tracks.get("short")
    else:
        audio_track = None
    return track, audio_track


def _build_props(
    script_json: dict,
    audio_meta: dict | None,
    composition: str,
    bgm_file: str | None = None,
    theme: str | None = None,
    hero_image: str | None = None,
    shorts_index: int = 0,
) -> dict:
    track, audio_track = _resolve_track(script_json, audio_meta, composition, shorts_index)
    props: dict = {
        "track": track,
        "variant": _variant(composition),
        "defaultSecondsPerScene": DEFAULT_SEC_PER_SCENE[composition],
        "hookMinSec": 3,
        "bgmFile": bgm_file or "bgm/ambient_calm.mp3",
        "theme": theme or "dark_blue",
    }
    if hero_image:
        props["heroImage"] = hero_image
    if audio_track:
        gap = audio_track.get("silence_gap_sec", 0.35)
        props["sceneTimings"] = [
            {"durationSec": s["duration_sec"] + gap, "startSec": s["start_sec"]}
            for s in audio_track["scenes"]
        ]
        # Remotion 은 file:// 불허 — public/ 로 복사 후 staticFile 경로로 참조
        TMP_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        src = Path(audio_track["full_audio_path"])
        dst_name = f"{src.stem}_{src.parent.parent.name}.wav"
        dst = TMP_AUDIO_DIR / dst_name
        shutil.copy2(src, dst)
        props["narrationAudioUrl"] = f"tmp_narration/{dst_name}"
    return props


def _render(composition: str, out_path: Path, props: dict) -> None:
    props_path = (out_path.parent / f".props-{composition}.json").resolve()
    props_path.write_text(json.dumps(props, ensure_ascii=False))
    cmd = [
        "npx",
        "remotion",
        "render",
        composition,
        str(out_path.resolve()),
        f"--props={props_path}",
    ]
    console.print(f"[cyan]▶ {' '.join(cmd)}[/cyan]")
    result = subprocess.run(cmd, cwd=REMOTION_DIR)
    if result.returncode != 0:
        console.print(f"[red]렌더 실패: {composition}[/red]")
        raise typer.Exit(code=result.returncode)
    console.print(f"[green]  ✓ {out_path}[/green]")


@app.command()
def main(
    script: Path = typer.Option(..., "--script", help="01_script.json 경로"),
    audio: Path = typer.Option(None, "--audio", help="03_audio.json 경로 (선택)"),
    out_dir: Path = typer.Option(None, "--out-dir", help="출력 폴더 (기본: script parent/06_render)"),
    only: str = typer.Option("all", "--only", help="long | shorts | all"),
    shorts_index: int = typer.Option(-1, "--shorts-index", help="특정 숏폼 인덱스만 렌더 (기본: 전체)"),
    bgm: str = typer.Option(None, "--bgm", help="BGM 파일 경로 (bgm/moonlight_magic.mp3 등)"),
    theme: str = typer.Option(None, "--theme", help="테마 키: dark_blue | warm_earth | cool_teal"),
    hero: str = typer.Option(None, "--hero", help="Hero 이미지 staticFile 키 (예: heroes/<run_id>.png)"),
) -> None:
    if not script.exists():
        console.print(f"[red]스크립트 없음: {script}[/red]")
        raise typer.Exit(code=1)

    script_data = json.loads(script.read_text())

    if audio is None:
        candidate = script.parent / "03_audio.json"
        audio = candidate if candidate.exists() else None

    audio_meta = None
    if audio and audio.exists():
        audio_meta = json.loads(audio.read_text())
        console.print(f"[green]✓ audio meta loaded[/green]: {audio.name}")
    else:
        console.print("[yellow]오디오 메타 없음 — 균등 duration + narration 없이 렌더[/yellow]")

    if out_dir is None:
        out_dir = script.parent / "06_render"
    out_dir.mkdir(parents=True, exist_ok=True)

    if only in ("long", "all", "both"):  # "both" 는 레거시 alias
        _render(
            "LongForm16x9",
            out_dir / "longform.mp4",
            _build_props(script_data, audio_meta, "LongForm16x9", bgm, theme, hero),
        )
    if only in ("shorts", "all", "both"):
        n_shorts = len(script_data.get("shorts", [script_data.get("short")]))
        indices = [shorts_index] if shorts_index >= 0 else list(range(n_shorts))
        for i in indices:
            _render(
                "Shorts9x16",
                out_dir / f"shorts_{i}.mp4",
                _build_props(script_data, audio_meta, "Shorts9x16", bgm, theme, hero, shorts_index=i),
            )


if __name__ == "__main__":
    app()
