"""Step 6: RemotionComposer — script + audio → mp4 (롱폼 + 숏폼).

기존 scripts/render_video.py 를 subprocess 로 호출. site.yaml 의 bgm_file 을 읽어
전달. 산출물은 logs/.../06_render/{shorts,longform}.mp4.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import yaml
from rich.console import Console

from ...schemas import ContentBundle

REPO_ROOT = Path(__file__).resolve().parents[3]
RENDER_SCRIPT = REPO_ROOT / "scripts" / "render_video.py"
console = Console()

_DEFAULT_THEMES = ["dark_blue", "warm_earth", "cool_teal"]
_DEFAULT_BGMS = [
    "bgm/moonlight_magic.mp3",
    "bgm/societys_dream.mp3",
    "bgm/ambient_calm.mp3",
]


def _hash_index(key: str, n: int) -> int:
    return int(hashlib.md5(key.encode()).hexdigest(), 16) % n


def _rotate(items: list[str], key: str) -> str:
    return items[_hash_index(key, len(items))]


def run(bundle: ContentBundle, run_dir: Path, only: str = "all") -> dict:
    site_cfg = yaml.safe_load((REPO_ROOT / "sites" / bundle.site_slug / "site.yaml").read_text())

    run_id = run_dir.name
    bgm_file = _rotate(site_cfg.get("bgm_files", _DEFAULT_BGMS), run_id) \
        if isinstance(site_cfg.get("bgm_files"), list) \
        else site_cfg.get("bgm_file", "bgm/ambient_calm.mp3")
    theme = _rotate(site_cfg.get("themes", _DEFAULT_THEMES), run_id) \
        if isinstance(site_cfg.get("themes"), list) or site_cfg.get("themes") is None \
        else site_cfg.get("theme", "dark_blue")
    hero_json = run_dir / "05_hero.json"
    hero_key: str | None = None
    if hero_json.exists():
        hero_key = json.loads(hero_json.read_text()).get("static_key")

    script_json = run_dir / "01_script.json"
    audio_json = run_dir / "03_audio.json"
    out_dir = run_dir / "06_render"

    if not script_json.exists() or not audio_json.exists():
        raise FileNotFoundError(f"script/audio json 누락: {script_json} / {audio_json}")

    cmd = [
        "uv", "run", "python", str(RENDER_SCRIPT),
        "--script", str(script_json),
        "--audio", str(audio_json),
        "--bgm", bgm_file,
        "--theme", theme,
        "--only", only,
    ]
    if hero_key:
        cmd.extend(["--hero", hero_key])
    console.print(
        f"  [cyan]→ render[/cyan] {only} (bgm={bgm_file}, theme={theme}, hero={hero_key or '-'})"
    )
    result = subprocess.run(cmd, cwd=REPO_ROOT)
    if result.returncode != 0:
        raise RuntimeError(f"render 실패: return={result.returncode}")

    outputs: dict = {"shorts": []}
    if only in ("long", "all", "both"):
        outputs["long"] = str(out_dir / "longform.mp4")
    if only in ("shorts", "all", "both"):
        # script.shorts 길이만큼 shorts_{i}.mp4 수집
        script_data = json.loads(script_json.read_text())
        n_shorts = len(script_data.get("shorts", [script_data.get("short")] if "short" in script_data else []))
        for i in range(n_shorts):
            outputs["shorts"].append(str(out_dir / f"shorts_{i}.mp4"))
    for p in [outputs.get("long")] + outputs["shorts"]:
        if p and not Path(p).exists():
            raise FileNotFoundError(f"렌더 결과 없음: {p}")
    return outputs
