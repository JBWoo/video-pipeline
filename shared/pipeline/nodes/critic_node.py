"""Step 2 (Critic): 스크립트 검수.

v2 — 두 단계 평가
1. 결정론적 바이너리 게이트 (이모지·금지어·글자수·씬 개수·CTA 유무).
   하나라도 실패하면 즉시 reject, LLM 호출 생략.
2. LLM Critic (ScriptWriter 와 다른 모델 패밀리 = Claude Haiku 4.5).
   훅 강도·정보 밀도·페르소나 톤 등 '품질' 만 채점.

LLM Critic 만 사용하던 v1 은 self-grading 편향 + 텍스트로는 TTS 품질 검출 불가 문제가 있었음.
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml
from rich.console import Console

from ...llm import claude_generate_json, generate_json
from ...schemas import ContentBundle, VideoScript
from .critic_gates import check_all as check_gates

REPO_ROOT = Path(__file__).resolve().parents[3]
AGENTS_YAML = REPO_ROOT / "shared" / "config" / "agents.yaml"
console = Console()


def _load_agent_cfg() -> dict:
    return yaml.safe_load(AGENTS_YAML.read_text())["critic"]


def _load_site_cfg(site_slug: str) -> dict:
    return yaml.safe_load((REPO_ROOT / "sites" / site_slug / "site.yaml").read_text())


def _call_critic_llm(prompt: str, cfg: dict) -> dict:
    provider = cfg.get("provider", "gemini")
    if provider == "claude":
        raw = claude_generate_json(
            prompt=prompt,
            model=cfg["model"],
            system=cfg["system"],
            temperature=cfg["temperature"],
        )
    else:
        raw = generate_json(
            prompt=prompt,
            model=cfg["model"],
            system=cfg["system"],
            temperature=cfg["temperature"],
        )
    if isinstance(raw, list) and raw:
        raw = raw[0]
    return raw


def run(bundle: ContentBundle, script: VideoScript, run_dir: Path) -> dict:
    cfg = _load_agent_cfg()
    site = _load_site_cfg(bundle.site_slug)
    critic_cfg = site.get("critic", {})
    pass_threshold = float(critic_cfg.get("pass_threshold", 6))

    # --- Stage 1: 바이너리 게이트 ---
    gates = check_gates(script, site)
    gate_results = [{"name": g.name, "passed": g.passed, "detail": g.detail} for g in gates]
    hard_fails = [g for g in gates if not g.passed]

    if hard_fails:
        result = {
            "stage": "gates_failed",
            "gates": gate_results,
            "decision": "reject",
            "overall_score": 0.0,
            "pass_threshold": pass_threshold,
            "reasons": [f"[{g.name}] {g.detail}" for g in hard_fails],
            "suggestions": [
                "위 게이트 실패 항목을 스크립트에서 먼저 제거한 후 재생성 필요.",
            ],
        }
        out_path = run_dir / "08_critic.json"
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2))
        console.print(f"  [red]✗ gates fail ({len(hard_fails)}/{len(gates)})[/red]")
        for g in hard_fails[:5]:
            console.print(f"    · {g.name}: {g.detail}")
        return result

    console.print(f"  [green]✓ gates pass ({len(gates)}/{len(gates)})[/green]")

    # --- Stage 2: LLM Critic (Claude Haiku 4.5) ---
    long_range = site["longform"]["target_char_count"]
    short_range = site["shorts"]["target_char_count"]
    user_prompt = cfg["user"].format(
        pass_threshold=pass_threshold,
        title=bundle.title,
        long_chars_min=long_range[0],
        long_chars_max=long_range[1],
        short_chars_min=short_range[0],
        short_chars_max=short_range[1],
        script_json=script.model_dump_json(exclude_none=False),
    )

    raw = _call_critic_llm(user_prompt, cfg)
    overall = float(raw.get("overall_score", 0))
    raw_decision = str(raw.get("decision", "reject")).lower()
    decision = "approve" if overall >= pass_threshold else "reject"
    if raw_decision in ("approve", "reject") and raw_decision != decision:
        console.print(f"  [yellow]⚠ critic 결정({raw_decision}) ↔ 점수({overall}) 불일치 → 점수 기준 적용[/yellow]")

    result = {
        "stage": "llm_scored",
        "gates": gate_results,
        "scores": raw.get("scores", {}),
        "overall_score": overall,
        "decision": decision,
        "pass_threshold": pass_threshold,
        "reasons": raw.get("reasons", []),
        "suggestions": raw.get("suggestions", []),
        "model": cfg["model"],
    }

    out_path = run_dir / "08_critic.json"
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2))

    badge = "[green]✓ approve[/green]" if decision == "approve" else "[red]✗ reject[/red]"
    console.print(f"  {badge} overall={overall} (threshold={pass_threshold}, model={cfg['model']})")
    for reason in result["reasons"][:3]:
        console.print(f"    · {reason}")

    return result
