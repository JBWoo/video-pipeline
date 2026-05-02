"""ScriptWriter 출력 스키마. visual 은 6종 블록 discriminated union."""
from __future__ import annotations

import re
from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, model_validator

# --- Visual Blocks ---

class _Base(BaseModel):
    model_config = {"extra": "forbid"}


class TitleCard(_Base):
    type: Literal["title_card"]
    title: str
    subtitle: str | None = None


class BigText(_Base):
    type: Literal["big_text"]
    text: str
    emphasis: Literal["normal", "highlight", "warning", "gold"] = "normal"
    subtitle: str | None = None


class Counter(_Base):
    type: Literal["counter"]
    value: str = Field(..., description="표시할 숫자/금액 문자열. 예: '16조 원', '100%', '1분'")
    label: str | None = Field(default=None, description="숫자 위에 붙는 소제목")
    trend: Literal["up", "down", "flat"] | None = None
    color: Literal["default", "red", "green", "gold", "blue"] = "default"


class Checklist(_Base):
    type: Literal["checklist"]
    items: list[str] = Field(..., min_length=1, max_length=5)


class StatRowItem(_Base):
    label: str
    value: str


class StatRow(_Base):
    type: Literal["stat_row"]
    stats: list[StatRowItem] = Field(..., min_length=2, max_length=4)


class Callout(_Base):
    type: Literal["callout"]
    text: str
    icon: Literal[
        "question", "warning", "info", "check", "arrow", "magnifier", "lightbulb"
    ] = "info"


VisualBlock = Annotated[
    Union[TitleCard, BigText, Counter, Checklist, StatRow, Callout],
    Field(discriminator="type"),
]


# --- Scene & Track ---

class SceneHint(BaseModel):
    text: str = Field(..., description="해당 씬의 내레이션 문장")
    visual: VisualBlock


class ScriptTrack(BaseModel):
    hook: str
    body: str
    cta: str
    scenes: list[SceneHint] = Field(default_factory=list)

    @property
    def narration_text(self) -> str:
        return f"{self.hook}\n\n{self.body}\n\n{self.cta}"


class SceneNumberCheckShort(BaseModel):
    angle: str = Field(..., description="A|B|C|D|E|F")
    per_scene: list[Literal["Y", "N"]] = Field(..., description="각 scene.text 에 숫자 포함 여부")
    numeric_count: int
    total: int


class SceneNumberCheck(BaseModel):
    """ScriptWriter 자가검증 — shorts scene 숫자 밀도."""
    shorts: list[SceneNumberCheckShort]
    total_numeric: int
    total_scenes: int
    ratio_percent: int


_NUM_RE = re.compile(r"\d")


class VideoScript(BaseModel):
    long: ScriptTrack
    # 1 blog post → 1 longform + N shorts (각각 다른 angle). 시니어 재무 니치에서
    # shorts 가 로컬 최적화 성과 ↑ (1.3k views / 11h / 131% watch-time 관찰 2026-04-25).
    shorts: list[ScriptTrack] = Field(..., min_length=1, max_length=5)
    # 자가검증 필드 — Gemini 에 density 를 의식하게 만드는 nudge.
    # 실제 검증은 아래 validator 가 scenes 를 직접 측정.
    scene_number_check: SceneNumberCheck | None = None

    @model_validator(mode="after")
    def _verify_density(self):
        """실제 scenes 와 self-check 의 정합성 + 밀도 게이트 마진 55% 검증."""
        actual_total = sum(len(s.scenes) for s in self.shorts)
        actual_numeric = sum(
            1 for s in self.shorts for sc in s.scenes if _NUM_RE.search(sc.text)
        )
        actual_ratio = (actual_numeric * 100) // max(actual_total, 1)
        if actual_ratio < 55:
            raise ValueError(
                f"shorts_number_density 실측 {actual_numeric}/{actual_total} "
                f"= {actual_ratio}% — 55% 이상 필요 (게이트 50% + 마진). "
                f"각 scene.text 에 숫자(금액·비율·연령·기간) 포함시켜 재작성하라. "
                f"특히 마지막 CTA 씬, 개념 설명 씬, 함정(D) angle 씬을 숫자형으로 전환."
            )
        return self
