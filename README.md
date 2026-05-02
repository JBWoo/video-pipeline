# video-pipeline

Blog post → YouTube 롱폼(16:9) + Shorts(9:16) 자동 변환·업로드 파이프라인.
LangGraph DAG · Source Adapter 패턴 · Remotion 모션그래픽 (외부 B-roll 미사용).

> **AI Product Pipeline 학습/레퍼런스 목적의 공개 스냅샷.**
> 실제 운영 사이트의 구체 정보(채널 ID, 도메인, 페르소나 등)는 모두 placeholder 로 치환되어 있습니다.

## 시스템 개요

```
ScriptWriter → SceneBreaker → TTSNode → CaptionAligner → RemotionComposer
            → ThumbnailGen → Critic ↔ Editor (max 2회) → Publisher → Indexer
```

- **Source Adapter 패턴**: 모든 콘텐츠 소스(블로그·노트·기사) 는 `ContentBundle` 스키마로 변환 후 파이프라인 진입. 파이프라인 자체는 소스를 모름.
- **운영 모드**: `draft` (unlisted 초안) / `schedule` (예약 발행) / `publish` (즉시 공개)
- **AI 공개 의무 준수**: `altered_content=true` 강제 (YouTube 2025.5 정책 — `shared/publisher/youtube.py`)

## Quick start

```bash
# 1) 의존성 설치
uv sync

# 2) 사이트 설정 (template 복사)
cp -R sites/example-site sites/my-site
# sites/my-site/site.yaml 의 placeholder 값을 본인 채널/블로그 값으로 교체

# 3) YouTube OAuth 1회 발급
python scripts/youtube_oauth_setup.py --site my-site

# 4) 드라이런 (렌더까지만, 업로드 스킵)
uv run python -m shared.pipeline.run --site my-site --dry-run

# 5) 본 실행
uv run python -m shared.pipeline.run --site my-site
```

## 디렉토리

| 경로 | 역할 |
|---|---|
| `shared/pipeline/` | LangGraph DAG, 9 노드 |
| `shared/adapters/` | 소스별 → ContentBundle 변환 어댑터 |
| `shared/llm/` | Claude / Gemini / Imagen 클라이언트 |
| `shared/tts/` | Supertonic / Voicebox TTS |
| `shared/remotion/` | Remotion 모션그래픽 컴포지션 |
| `shared/publisher/` | YouTube Data API 업로드 + 재생목록 |
| `shared/platforms/` | Discord webhook 등 알림 채널 |
| `sites/<slug>/` | 사이트별 운영 설정 (`site.yaml`) + 시크릿(`secrets/`, gitignored) |
| `docs/` | blueprint · architecture · agent-guide · decisions · solutions |

## 큐레이션 (사람이 만지는 곳)

| 파일 | 무엇을 조정하나 |
|---|---|
| `shared/config/agents.yaml` | 모든 에이전트 프롬프트·모델·온도·평가기준 |
| `sites/<slug>/site.yaml` | 사이트별 페르소나·voice_preset·채널ID·금지표현 |
| `sites/<slug>/prompts/<agent>.yaml` | 사이트별 프롬프트 오버라이드 (선택) |
| `shared/references/banned_phrases.yaml` | 금지표현 |
| `shared/remotion/src/compositions/*.tsx` | 영상 레이아웃 |
| `shared/remotion/src/components/AnimatedCaption.tsx` | 자막 애니메이션 |

## YouTube 쿼터 운용

- 일 10,000 units, `videos.insert` = 1,600 units/건
- 본 파이프라인 일일 소비 ≈ 3,200 (롱 + 숏 1세트) → 여유 6,800
- 쿼터 초과 시 다음 날 자동 재개 (수동 개입 불필요)

## 주요 기술 결정

- [001 — Remotion 선택](docs/decisions/001-remotion-choice.md) (vs MoviePy/FFmpeg)
- [002 — TTS Supertonic](docs/decisions/002-tts-supertonic.md)
- [003 — Source Adapter 패턴](docs/decisions/003-source-adapter.md)

설계서 전체: [docs/blueprint.md](docs/blueprint.md) · 아키텍처: [docs/architecture.md](docs/architecture.md)

## 라이선스

MIT (별도 LICENSE 참고). Remotion 자체는 Remotion 라이선스 별도 확인 필요.

## Author

AI PM [Jongbum Woo](https://www.jongbumwoo.com) · AI 제품 0-to-1 / agentic workflow 설계
