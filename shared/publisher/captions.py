"""SRT 자막 생성 + YouTube 챕터 마커 빌더.

입력: TTSNode 가 생성한 03_audio.json 의 scenes (start_sec + duration_sec + text).
출력:
- srt_from_audio_scenes() — captions.insert 에 업로드할 SRT 텍스트
- chapters_from_audio_scenes() — description 에 삽입할 'mm:ss 제목' 다중라인

YouTube 챕터 규칙
- 첫 챕터는 0:00
- 최소 3개
- 각 챕터 간격 ≥ 10초
- 영상에 챕터를 적용시키려면 description 에 위 형식 라인이 연속으로 등장해야 함
"""
from __future__ import annotations

import re

_TITLE_TRUNC_LEN = 28
_END_PUNCT = re.compile(r"[\.\!\?。！？]$")


def _format_time_srt(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _format_time_chapter(seconds: float) -> str:
    s = int(seconds)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    if h:
        return f"{h:d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def srt_from_audio_scenes(scenes: list[dict], *, gap_sec: float = 0.35) -> str:
    """audio_scenes → SRT.

    각 scene 은 한 자막 블록. end = start + duration - small_gap (다음 scene 과 안 겹치게).
    """
    blocks: list[str] = []
    for i, sc in enumerate(scenes):
        start = float(sc.get("start_sec", 0.0))
        duration = float(sc.get("duration_sec", 0.0))
        end = start + max(duration - gap_sec * 0.3, 0.5)
        text = (sc.get("text") or "").strip().replace("\n", " ")
        if not text:
            continue
        blocks.append(
            f"{i + 1}\n{_format_time_srt(start)} --> {_format_time_srt(end)}\n{text}\n"
        )
    return "\n".join(blocks)


def _scene_to_chapter_title(text: str) -> str:
    """씬 본문 → 챕터 제목 (≤28자, 의미 단위 우선)."""
    text = text.strip()
    # 한국어 어미·문장부호 깎기 + 첫 절(쉼표 전)에 한정
    head = re.split(r"[,，]", text, maxsplit=1)[0].strip()
    if len(head) >= 8 and len(head) <= _TITLE_TRUNC_LEN:
        head = _END_PUNCT.sub("", head)
        return head
    if len(head) > _TITLE_TRUNC_LEN:
        return head[: _TITLE_TRUNC_LEN - 1].rstrip() + "…"
    # 너무 짧으면 원문 사용
    if len(text) <= _TITLE_TRUNC_LEN:
        return _END_PUNCT.sub("", text)
    return text[: _TITLE_TRUNC_LEN - 1].rstrip() + "…"


def chapters_from_audio_scenes(
    scenes: list[dict],
    *,
    target_count: int = 5,
    min_gap_sec: float = 12.0,
) -> str | None:
    """audio_scenes → YouTube 챕터 라인.

    반환값이 None 이면 챕터 조건 미달 (3개 미만) → 호출자는 description 에 챕터 섹션 생략.
    """
    if not scenes or len(scenes) < 3:
        return None

    # 균등 분할 인덱스
    n = len(scenes)
    step = max(1, n // target_count)
    candidates: list[tuple[float, str]] = []
    for i in range(0, n, step):
        sc = scenes[i]
        start = float(sc.get("start_sec", 0.0))
        text = (sc.get("text") or "").strip()
        if not text:
            continue
        # 첫 챕터는 강제 0:00
        if not candidates:
            start = 0.0
        candidates.append((start, _scene_to_chapter_title(text)))

    # 간격 ≥ min_gap_sec 강제 (너무 가까운 챕터 제거)
    pruned: list[tuple[float, str]] = []
    for start, title in candidates:
        if pruned and (start - pruned[-1][0]) < min_gap_sec:
            continue
        pruned.append((start, title))

    if len(pruned) < 3:
        return None

    return "\n".join(f"{_format_time_chapter(start)} {title}" for start, title in pruned)
