"""Step 1: ScriptWriter — ContentBundle → VideoScript (롱·숏 2트랙)."""
from __future__ import annotations

import json
from pathlib import Path

import yaml
from pydantic import ValidationError

from ...llm import generate_json
from ...schemas import ContentBundle, VideoScript

REPO_ROOT = Path(__file__).resolve().parents[3]
AGENTS_YAML = REPO_ROOT / "shared" / "config" / "agents.yaml"
MAX_RETRIES = 2


def _load_agent_cfg() -> dict:
    return yaml.safe_load(AGENTS_YAML.read_text())["script_writer"]


def _load_site_cfg(site_slug: str) -> dict:
    path = REPO_ROOT / "sites" / site_slug / "site.yaml"
    return yaml.safe_load(path.read_text())


def _call_llm(prompt: str, cfg: dict) -> dict:
    raw = generate_json(
        prompt=prompt,
        model=cfg["model"],
        system=cfg["system"],
        temperature=cfg["temperature"],
    )
    if isinstance(raw, list) and raw:
        raw = raw[0]
    return raw


def _build_revision_suffix(revision_context: dict) -> str:
    """이전 Critic reject 결과를 받아 ScriptWriter 가 개선하도록 프롬프트 꼬리에 붙임."""
    prev_script = revision_context.get("previous_script") or {}
    critic = revision_context.get("critic_result") or {}
    attempt_no = int(revision_context.get("attempt_no", 2))

    gate_fails = [g for g in (critic.get("gates") or []) if not g.get("passed")]
    reasons = critic.get("reasons") or []
    suggestions = critic.get("suggestions") or []
    overall = critic.get("overall_score")
    threshold = critic.get("pass_threshold")

    lines = [
        "",
        f"## ⚠ 재시도 #{attempt_no} — 이전 시도가 Critic 에서 reject 됨",
        f"이전 점수: {overall} (통과 기준 {threshold}). 아래 사유를 모두 반영해 다시 작성하라.",
    ]
    if gate_fails:
        lines.append("### 결정론적 게이트 실패 (반드시 해결)")
        for g in gate_fails:
            lines.append(f"- [{g.get('name')}] {g.get('detail')}")
    if reasons:
        lines.append("### Critic reason")
        for r in reasons[:8]:
            lines.append(f"- {r}")
    if suggestions:
        lines.append("### Critic suggestion (반영 권장)")
        for s in suggestions[:8]:
            lines.append(f"- {s}")
    lines.append("### 이전 스크립트 (수정 대상)")
    lines.append("```json")
    lines.append(json.dumps(prev_script, ensure_ascii=False)[:6000])
    lines.append("```")
    lines.append("위 결함을 모두 제거하면서 동일한 출력 스키마로 다시 생성하라.")
    return "\n".join(lines)


def run(
    bundle: ContentBundle,
    run_dir: Path,
    revision_context: dict | None = None,
) -> VideoScript:
    cfg = _load_agent_cfg()
    site = _load_site_cfg(bundle.site_slug)

    long_range = site["longform"]["target_char_count"]
    short_range = site["shorts"]["target_char_count"]

    user_prompt = cfg["user"].format(
        persona=bundle.persona,
        title=bundle.title,
        tags=", ".join(bundle.tags),
        body_md=bundle.body_md,
        long_chars_min=long_range[0],
        long_chars_max=long_range[1],
        short_chars_min=short_range[0],
        short_chars_max=short_range[1],
    )
    if revision_context:
        user_prompt = user_prompt + _build_revision_suffix(revision_context)

    last_error: Exception | None = None
    current_prompt = user_prompt
    for attempt in range(MAX_RETRIES + 1):
        raw = _call_llm(current_prompt, cfg)
        try:
            script = VideoScript.model_validate(raw)
            break
        except ValidationError as e:
            last_error = e
            errors_summary = "\n".join(
                f"- {'.'.join(str(p) for p in err['loc'])}: {err['msg']}"
                for err in e.errors()[:10]
            )
            current_prompt = (
                user_prompt
                + "\n\n## 이전 시도 검증 실패 — 아래 오류 수정\n"
                + errors_summary
                + "\n\n특히 stat_row 는 stats 2개 이상, checklist 는 items 1개 이상 필수."
            )
            if attempt == MAX_RETRIES:
                raise
    else:
        raise RuntimeError(f"ScriptWriter 재시도 실패: {last_error}")

    out_path = run_dir / "01_script.json"
    out_path.write_text(script.model_dump_json(indent=2, exclude_none=False))
    return script
