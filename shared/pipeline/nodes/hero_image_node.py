"""Step: HeroImage — 영상 배경용 이미지 1장 생성 (Gemini 2.5 Flash Image).

Script 생성 후 TTS/렌더 전에 실행. bundle.title + tags + hook 으로 프롬프트 구성.
저장: logs/.../05_hero.png + remotion/public/heroes/<run_id>.png.
반환: {"path": str, "prompt": str, "cost_usd": 0.039}

site.yaml:
  hero_image:
    enabled: true
    model: "gemini-2.5-flash-image-preview"
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import yaml
from rich.console import Console

from ...llm.imagen import generate_image
from ...schemas import ContentBundle, VideoScript

REPO_ROOT = Path(__file__).resolve().parents[3]
REMOTION_PUBLIC = REPO_ROOT / "shared" / "remotion" / "public"
console = Console()

_PROMPT_TEMPLATE = """\
Korean educational YouTube thumbnail-style illustration for a senior-targeted video.

Topic: {title}
Key hook: {hook}
Tags: {tags}

Requirements:
- Muted, cinematic color palette (will be dimmed 70% behind text overlay)
- Conceptual / symbolic, NOT literal person portraits
- Warm, trustworthy mood — 60대 한국 시청자를 위한 재무·복지 주제
- No text, no logos, no watermarks
- Wide composition with central/slight-off-center focal point
- Avoid clichés (no stock-photo smiling seniors on park benches)
- Style: soft editorial illustration or textured painterly render
"""


def _load_site_cfg(site_slug: str) -> dict:
    return yaml.safe_load((REPO_ROOT / "sites" / site_slug / "site.yaml").read_text())


def run(bundle: ContentBundle, script: VideoScript, run_dir: Path) -> dict:
    site = _load_site_cfg(bundle.site_slug)
    cfg = site.get("hero_image") or {}

    if not cfg.get("enabled", True):
        console.print("  [yellow]hero_image disabled — 스킵[/yellow]")
        return {"skipped": True}

    prompt = _PROMPT_TEMPLATE.format(
        title=bundle.title,
        hook=script.long.hook,
        tags=", ".join(bundle.tags[:6]),
    )

    out_path = run_dir / "05_hero.png"
    model = cfg.get("model", "gemini-2.5-flash-image-preview")
    console.print(f"  [cyan]→ hero image[/cyan] ({model}, 16:9)")
    generate_image(prompt=prompt, out_path=out_path, model=model, aspect_ratio="16:9")

    # Remotion 은 file:// 를 허용하지 않음 → public/ 로 복사 후 staticFile 키 반환
    public_dir = REMOTION_PUBLIC / "heroes"
    public_dir.mkdir(parents=True, exist_ok=True)
    public_name = f"{run_dir.name}.png"
    shutil.copy2(out_path, public_dir / public_name)
    static_key = f"heroes/{public_name}"

    result = {
        "path": str(out_path),
        "static_key": static_key,
        "prompt": prompt,
        "model": model,
        "cost_usd_estimate": 0.039,
    }
    (run_dir / "05_hero.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    console.print(f"    ✓ {out_path.name} → public/{static_key}")
    return result
