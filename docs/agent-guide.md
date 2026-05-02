# Agent Guide — 다른 에이전트가 영상 파이프라인을 다룰 때 참고할 문서

> 대상: 이 파이프라인을 호출·수정·확장하려는 다른 Claude Code 에이전트
> 단일 진입점: `ContentBundle` 스키마
> 설계 문서: [[video-pipeline/docs/blueprint|blueprint.md]] · 아키텍처: [[video-pipeline/docs/architecture|architecture.md]]

---

## 이 파이프라인이 하는 일 (한 줄)

**임의의 한국어 텍스트 콘텐츠(`ContentBundle`)를 받아 YouTube 롱폼 + Shorts 영상 세트로 자동 변환·업로드한다.**

---

## 호출 방법

### 1. 블로그 포스트 기반 (기본)

```bash
cd /Users/jb_ai/workspace/video-pipeline
uv run python -m shared.pipeline.run --site example-site
uv run python -m shared.pipeline.run --site example-site --dry-run   # 렌더까지만, 업로드 스킵
uv run python -m shared.pipeline.run --site example-site --mode draft|schedule|publish
```

### 2. 임의 ContentBundle 주입 (향후)

```python
from shared.schemas import ContentBundle
from shared.pipeline import run_from_bundle

bundle = ContentBundle(
    source_id="custom:2026-04-23-001",
    title="...",
    body_md="...",
    tags=["은퇴", "부수입"],
    persona="(예시) 친근한 존댓말",
    target_platforms=["youtube_long", "youtube_shorts"],
    source_meta={},
    voice_preset="supertonic/jisoo_v2",
    site_slug="example-site",
)
run_from_bundle(bundle, mode="draft")
```

### 3. 특정 노드만 재실행 (디버그)

```bash
uv run python -m shared.pipeline.run --site example-site --resume-from step6 --run-id <run_id>
```

---

## 새 소스를 추가하려면

1. `shared/adapters/` 에 `<name>_adapter.py` 생성
2. 해당 소스 → `ContentBundle` 변환 함수 1개 구현
3. `shared/adapters/__init__.py` 의 레지스트리에 등록
4. 파이프라인 코드는 **절대 수정 금지** — Adapter 계층에서 스키마를 맞추는 것이 이 아키텍처의 핵심 계약

---

## 출력물 읽는 법

- **상태 머신 현재값**: `logs/{date}/{slug}/{run_id}/state.json` 의 `status`
- **최종 영상**: `output/{run_id}/{longform|shorts}.mp4`
- **업로드 결과**: `logs/.../09_publish_result.json`
- **품질 평가**: `logs/.../08_critic.json` (점수 6점 미만 = 재시도 또는 에스컬레이션)
- **블로그 역링크**: `state/{slug}/index.jsonl` 의 `source_bundle_id` 필드

---

## 수정할 때 건드려야 할 곳 (우선순위)

| 바꾸고 싶은 것 | 먼저 볼 파일 |
|---------------|-------------|
| 영상 톤·말투·페르소나 | `sites/<slug>/site.yaml` + `sites/<slug>/prompts/scripts.yaml` |
| 금지표현 | `shared/references/banned_phrases.yaml` (blog/과 공유) |
| 씬 수·길이 | `shared/config/agents.yaml` 의 scene_breaker 프롬프트 |
| TTS 보이스 | `sites/<slug>/site.yaml` 의 `voice_preset` |
| 자막 스타일·애니메이션 | `shared/remotion/src/components/AnimatedCaption.tsx` |
| 영상 레이아웃 | `shared/remotion/src/compositions/{LongForm16x9,Shorts9x16}.tsx` |
| 썸네일 디자인 | `scripts/gen_thumbnail.py` + `sites/<slug>/brand/` |
| 업로드 메타데이터 톤 | `.claude/skills/youtube-metadata-writer/SKILL.md` |

**새 LangGraph 노드 추가는 최후의 수단.** 먼저 프롬프트·설정을 의심하라 (blog/ CLAUDE.md 의 "변경 원칙 4가지" 계승).

---

## 에스컬레이션이 떴을 때

`logs/{date}/{slug}/{run_id}/08_critic.json` 의 `decision=reject` 2회 또는 `state.json` 의 `status=escalated`:

1. `08_critic.json` 의 feedback 읽고 원인 파악
2. 소스 블로그 포스트 품질 문제인지 (blog/ 쪽 재검토 필요) / 스크립트 생성 프롬프트 문제인지 구분
3. 스크립트 프롬프트 수정은 `sites/<slug>/prompts/scripts.yaml` 에
4. 같은 패턴 2회 이상 반복 시 `shared/config/agents.yaml` 본체 수정 고려

`09_publish_result.json` 의 `status=quotaExceeded`:
- 당일 쿼터 소진 — 다음 날 재개. 수동 개입 불필요.
- 반복되면 Google Cloud Console 에서 quota 증가 요청 고려.

---

## 파이프라인을 다른 에이전트로 확장하려면

- **새 플랫폼 업로드 추가**: `shared/publisher/` 아래에 `<platform>.py` 추가 + Step 9 Publisher 노드에 분기 추가
- **새 품질 평가 축 추가**: `.claude/skills/video-critic/SKILL.md` 의 평가 루브릭만 수정
- **병렬 영상 생성 (여러 소스 동시)**: 현 설계는 단일 런. 병렬이 필요하면 `scripts/backfill.py` 병렬화 검토 (Pexels rate limit 주의)

---

## 하지 말아야 할 것

- ❌ `altered content=true` 파라미터 제거 (YouTube 정책 위반)
- ❌ TTS로 XTTS v2 사용 (CPML 라이선스 — 수익화 채널 금지)
- ❌ BGM에 YouTube Audio Library 외 사용 (저작권)
- ❌ ContentBundle 스키마를 어댑터 외부에서 변형
- ❌ logs/ 폴더를 git에 커밋 (`.gitignore` 필수)
- ❌ secrets/ 폴더 커밋

---

## 참고

- 상위 정책: [[.claude/CLAUDE|/Users/jb_ai/workspace/.claude/CLAUDE.md]]
- blog 파이프라인 가이드: [/Users/jb_ai/workspace/blog/CLAUDE.md](../../blog/CLAUDE.md)
- blueprint 스킬: `/Users/jb_ai/workspace/tools/meta-skills/.claude/skills/blueprint/`
- skill-creator 스킬 (스킬 구현 시 필수 사용)
