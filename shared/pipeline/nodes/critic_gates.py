"""Critic 의 결정론적 바이너리 게이트.

LLM self-grading 편향을 회피하기 위해 regex/수치 기반 hard fail 먼저 체크.
LLM Critic 은 이후 '품질'만 채점.

v2 (2026-04-25): VideoScript.shorts 리스트화 대응 — 각 숏폼마다 게이트 반복.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from ...schemas import VideoScript

REPO_ROOT = Path(__file__).resolve().parents[3]
BANNED_YAML = REPO_ROOT / "shared" / "references" / "banned_phrases.yaml"

_EMOJI_RE = re.compile(
    "[" "\U0001F000-\U0001FFFF" "\U00002600-\U000027BF" "\U0001F300-\U0001F6FF" "\U0001F900-\U0001F9FF" "]"
)


@dataclass
class GateResult:
    name: str
    passed: bool
    detail: str


def _load_banned() -> list[str]:
    if not BANNED_YAML.exists():
        return []
    data = yaml.safe_load(BANNED_YAML.read_text())
    return list(data.get("banned_phrases", []))


def _flatten(track) -> str:
    parts = [track.hook, track.body, track.cta]
    for scene in track.scenes:
        parts.append(scene.text)
    return "\n".join(parts)


def _tracks(script: VideoScript):
    """평가 대상 트랙 반복자. (label, track) 튜플 yield."""
    yield ("long", script.long)
    for i, s in enumerate(script.shorts):
        yield (f"short_{i}", s)


def check_all(script: VideoScript, site_cfg: dict) -> list[GateResult]:
    banned = _load_banned()
    long_min, long_max = site_cfg["longform"]["target_char_count"]
    short_min, short_max = site_cfg["shorts"]["target_char_count"]

    results: list[GateResult] = []

    # --- 게이트 0: shorts 개수 (최소 3개 권장) ---
    n_shorts = len(script.shorts)
    results.append(GateResult(
        name="shorts_count",
        passed=n_shorts >= 1 and n_shorts <= 5,
        detail=f"{n_shorts}개 (목표 1-5, 권장 3)",
    ))

    # --- 게이트 1: 이모지 금지 ---
    for name, track in _tracks(script):
        text = _flatten(track)
        emojis = _EMOJI_RE.findall(text)
        results.append(GateResult(
            name=f"emoji_free[{name}]",
            passed=len(emojis) == 0,
            detail=f"emoji {len(emojis)}개" if emojis else "ok",
        ))

    # --- 게이트 2: 금지어 ---
    for name, track in _tracks(script):
        text = _flatten(track)
        hits = [p for p in banned if p in text]
        results.append(GateResult(
            name=f"no_banned[{name}]",
            passed=len(hits) == 0,
            detail=("금지어: " + ", ".join(hits[:5])) if hits else "ok",
        ))

    # --- 게이트 3: 본문 글자 수 범위 ---
    long_chars = len(script.long.body)
    results.append(GateResult(
        name="long_body_chars",
        passed=long_min <= long_chars <= long_max,
        detail=f"{long_chars}자 (목표 {long_min}-{long_max})",
    ))
    for i, s in enumerate(script.shorts):
        short_chars = len(s.body)
        results.append(GateResult(
            name=f"short_{i}_body_chars",
            passed=short_min <= short_chars <= short_max,
            detail=f"{short_chars}자 (목표 {short_min}-{short_max})",
        ))

    # --- 게이트 4: 씬 개수 ---
    results.append(GateResult(
        name="long_scene_count",
        passed=18 <= len(script.long.scenes) <= 40,
        detail=f"{len(script.long.scenes)}씬 (목표 18-40)",
    ))
    for i, s in enumerate(script.shorts):
        results.append(GateResult(
            name=f"short_{i}_scene_count",
            passed=6 <= len(s.scenes) <= 8,
            detail=f"{len(s.scenes)}씬 (목표 6-8)",
        ))

    # --- 게이트 5: Hook 길이 ---
    for i, s in enumerate(script.shorts):
        results.append(GateResult(
            name=f"short_{i}_hook_length",
            passed=len(s.hook) <= 80,
            detail=f"hook {len(s.hook)}자",
        ))

    # --- 게이트 6: CTA 존재 ---
    all_cta = bool(script.long.cta.strip()) and all(bool(s.cta.strip()) for s in script.shorts)
    results.append(GateResult(
        name="cta_present",
        passed=all_cta,
        detail="all present" if all_cta else "missing",
    ))

    # --- 게이트 7: 질문형 CTA (C) — CTA 안에 최소 1개 질문 포함 ---
    # '?' 가 CTA 어디든 있으면 통과. 한국어 "~인가요", "~까요", "~ㄹ까요", "~세요?" 등 포괄.
    for name, track in _tracks(script):
        has_question = "?" in track.cta or "？" in track.cta
        results.append(GateResult(
            name=f"cta_question[{name}]",
            passed=has_question,
            detail="질문 포함" if has_question else f"질문 없음: '{track.cta[-40:]}'",
        ))

    # --- 게이트 8: 숏폼 숫자 밀도 (D) — 숏폼 전체 scene 합산 50% 이상 ---
    # per-short 50% 는 "함정/오해" 같은 개념 angle 에서 탈락률 너무 높음.
    # 전체 합산으로 평가해 angle 별 편차 허용 (전반적으로 수치가 촘촘하면 OK).
    num_re = re.compile(r"\d")
    total_scenes = sum(len(s.scenes) for s in script.shorts)
    scenes_with_num = sum(
        1 for s in script.shorts for sc in s.scenes if num_re.search(sc.text)
    )
    per_short_counts = []
    for i, s in enumerate(script.shorts):
        n = sum(1 for sc in s.scenes if num_re.search(sc.text))
        per_short_counts.append(f"s{i}:{n}/{len(s.scenes)}")
    ratio = scenes_with_num / max(total_scenes, 1)
    results.append(GateResult(
        name="shorts_number_density",
        passed=ratio >= 0.5,
        detail=f"합산 {scenes_with_num}/{total_scenes} ({int(ratio*100)}%, 목표 50%+) [{', '.join(per_short_counts)}]",
    ))

    return results
