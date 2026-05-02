# Video Pipeline — Operator Guide

블로그 포스트 → YouTube 롱폼(16:9) + Shorts(9:16) 자동 영상화 파이프라인.
1호 사이트: `sites/example-site/` — site.yaml 의 placeholder 를 본인 채널 값으로 교체해서 사용.

> 설계서: [[video-pipeline/docs/blueprint|docs/blueprint.md]]
> 아키텍처: [[video-pipeline/docs/architecture|docs/architecture.md]]
> 다른 에이전트용 가이드: [[video-pipeline/docs/agent-guide|docs/agent-guide.md]]
> 채널 셋업: [docs/youtube-setup-guide.md](docs/youtube-setup-guide.md)

## 시스템 개요

LangGraph DAG 9노드 — ScriptWriter → SceneBreaker → TTSNode → CaptionAligner → RemotionComposer → ThumbnailGen → Critic↔Editor(max 2회) → Publisher → Indexer. (외부 B-roll 미사용, 순수 Remotion 모션그래픽)

**Source Adapter 패턴**: 모든 소스는 `ContentBundle` 스키마로 변환 후 파이프라인 진입. 파이프라인 자체는 소스를 모름.

운영 모드 (blog/ 와 동일):
- `draft` (기본): unlisted 초안. YPP 승인 전.
- `schedule`: 예약 발행 (KST 09:00 기본).
- `publish`: 즉시 공개.

## 실행 명령

```bash
# 1회 실행 (example-site 최신 포스트 1개)
uv run python -m shared.pipeline.run --site example-site

# 드라이런 (렌더까지만, 업로드 스킵)
uv run python -m shared.pipeline.run --site example-site --dry-run

# N개 일괄 (YouTube 쿼터 자동 준수)
uv run python scripts/backfill.py --site example-site --count 3

# 특정 노드부터 재개
uv run python -m shared.pipeline.run --site example-site --resume-from step6 --run-id <run_id>
```

## 큐레이션 (사람이 만지는 곳)

| 파일 | 무엇을 조정하나 |
|------|----------------|
| `shared/config/agents.yaml` | 모든 에이전트 프롬프트·모델·온도·평가기준 |
| `sites/<slug>/site.yaml` | 사이트별 페르소나·voice_preset·채널ID·금지표현 |
| `sites/<slug>/prompts/<agent>.yaml` | 사이트별 프롬프트 오버라이드 (선택) |
| `shared/references/banned_phrases.yaml` | 금지표현 (blog/과 공유) |
| `shared/remotion/src/compositions/*.tsx` | 영상 레이아웃 |
| `shared/remotion/src/components/AnimatedCaption.tsx` | 자막 애니메이션 |

## 새 사이트 추가

```bash
python scripts/new_site.py --slug my-blog --blog-site example-site
# 1. sites/my-blog/site.yaml 편집
# 2. GCP OAuth client → sites/my-blog/secrets/oauth_client.json
# 3. python scripts/youtube_oauth_setup.py --site my-blog
```

## 에스컬레이션 처리

`logs/{date}/{slug}/{run_id}/` 확인:
- `08_critic.json` decision=reject 2회 → 스크립트 프롬프트 또는 소스 포스트 품질 점검
- `09_publish_result.json` status=error/quotaExceeded → 토큰·쿼터 점검 ([youtube-setup-guide.md](docs/youtube-setup-guide.md))
- `state.json` status=escalated → 사람 검토 필요, 위 두 파일부터 확인

`state/<slug>/index.jsonl` 의 `fallback_tts_used` 누적 시 Supertonic 상태 점검.

## YouTube 쿼터 관리

- 일 10,000 units, `videos.insert` = 1,600 units/건
- 본 파이프라인 일일 소비 = 3,200 (롱 + 숏), 여유 6,800
- 쿼터 초과 시 다음 날 자동 재개 (수동 개입 불필요)

## AI 공개 의무

**모든 업로드는 `altered content=true` 강제.** `shared/publisher/youtube.py` 에서 파라미터 고정. 제거 금지 (YouTube 2025.5 정책 위반 = 채널 정지 리스크).

## 변경 원칙 4가지

| 원칙 | 자기 검증 |
|------|----------|
| **구현 전에 생각하라** — 영향받는 노드를 먼저 적시 | "내 가정을 명시했는가?" |
| **단순함 우선** — 새 노드보다 프롬프트 수정 먼저 | "시니어 엔지니어가 '복잡하다' 할까?" |
| **수술적 변경** — 1개 노드만 수정, ContentBundle 스키마 유지 | "변경 줄이 모두 요청에 직결되는가?" |
| **목표 중심** — `--dry-run` 후 logs 비교로 검증 | "성공/실패 객관적 판단 가능한가?" |

**트레이드오프**: 신중함 > 속도. YouTube 정책·저작권 위반은 채널 정지로 이어지므로 작업 축소 판단에 보수적으로 편향.

## 잘 작동 신호

- Critic 평균 점수 7점 이상 안정
- 에스컬레이션 주 1건 미만
- 새 소스 어댑터 추가가 파이프라인 코드 수정 없이 끝남
- 쿼터 초과 없이 일 1 영상 세트 꾸준 발행

## 스킬 구현 규칙

모든 스킬 (`.claude/skills/*`) 은 반드시 `skill-creator` 를 통해 생성할 것. 직접 SKILL.md 수동 작성 금지.
