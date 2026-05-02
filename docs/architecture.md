# Video Pipeline — Architecture

> 설계 문서: [[video-pipeline/docs/blueprint|blueprint.md]]
> 작성일: 2026-04-23

시각적 이해와 데이터 흐름 추적을 위한 문서. 세부 스펙은 blueprint.md 참조.

---

## 1. 레이어 구조

```
┌─────────────────────────────────────────────────────────────────┐
│                    SOURCE ADAPTER LAYER                         │
│  ┌──────────────┐  ┌─────────────┐  ┌────────────┐  ┌────────┐  │
│  │BloggerAdapter│  │MarkdownSrc  │  │ URL Src    │  │Manual  │  │
│  │ (1호 구현)   │  │ (Phase 7+)  │  │(Phase 7+)  │  │Input   │  │
│  └──────┬───────┘  └──────┬──────┘  └─────┬──────┘  └───┬────┘  │
│         └─────────────────┴───────┬───────┴────────────┘        │
│                                   ▼                             │
│                         {ContentBundle schema}                  │
└───────────────────────────────────┬─────────────────────────────┘
                                    │
┌───────────────────────────────────▼─────────────────────────────┐
│            VIDEO PIPELINE (LangGraph DAG — 독립)                 │
│                                                                 │
│   ScriptWriter ──► SceneBreaker ──► AssetGatherer              │
│        │                 │                 │                    │
│        ▼                 ▼                 ▼                    │
│     TTSNode      CaptionAligner    RemotionComposer            │
│        │                 │                 │                    │
│        └────── ThumbnailGen ──── Critic↔Editor                 │
│                      │                 │                        │
│                      ▼                 ▼                        │
│                 Publisher ──────► Indexer                       │
└─────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
              ┌─────────────────────────────────────┐
              │  PLATFORM PUBLISHER (extensible)    │
              │  ┌──────────┐  ┌─────────────────┐  │
              │  │ YouTube  │  │ Instagram(TBD)  │  │
              │  │ Data API │  │ TikTok(TBD)     │  │
              │  └──────────┘  └─────────────────┘  │
              └─────────────────────────────────────┘
```

---

## 2. ContentBundle 스키마 (pydantic 예시)

```python
class ContentBundle(BaseModel):
    source_id: str                  # "blog:example-site:post-12345"
    title: str
    body_md: str                    # 본문 markdown
    tags: list[str]
    persona: str                    # site.yaml 에서 주입
    target_platforms: list[Literal["youtube_long", "youtube_shorts"]]
    source_meta: dict               # adapter별 원본 메타 (blog url, 발행일 등)
    voice_preset: str               # Supertonic voice id
    site_slug: str                  # "example-site"
```

모든 어댑터는 이 스키마를 준수해야 하며, 파이프라인은 이 스키마 외 어떤 소스 정보도 알지 못한다.

---

## 3. 데이터 흐름 (파일 기반)

LangGraph DAG 노드 간 데이터 전달은 **파일 경로**로 한다 (prompt inline 최소화):

```
logs/{date}/{slug}/{run_id}/
  00_content_bundle.json      ← Source Adapter 산출
  01_script.json              ← ScriptWriter
  02_scenes.json              ← SceneBreaker
  03_assets.json              ← AssetGatherer
  04_audio/
    longform.wav
    shorts.wav
  05_captions.json
  06_render/
    longform.mp4
    shorts.mp4
  07_thumbnail.png
  08_critic.json
  09_publish_result.json
  state.json                  ← 현재 상태 머신
```

각 노드는 이전 단계 파일 경로를 받아 다음 단계 파일을 쓰고 상태를 갱신한다.

---

## 4. Remotion 서브프로젝트 구조

```
shared/remotion/
├── package.json               # remotion, react, typescript
├── remotion.config.ts
├── src/
│   ├── Root.tsx               # composition 등록
│   ├── compositions/
│   │   ├── LongForm16x9.tsx   # 1920×1080, 5-8min
│   │   └── Shorts9x16.tsx     # 1080×1920, 30-60s
│   ├── components/
│   │   ├── Scene.tsx
│   │   ├── AnimatedCaption.tsx   # word-level highlight
│   │   ├── HookOverlay.tsx
│   │   └── BrandIntroOutro.tsx
│   └── props/
│       └── VideoProps.ts      # Python과 공유할 TS 타입
└── public/
    ├── fonts/Pretendard/
    └── bgm/
```

**Props 스키마 동기화**: Python `shared/schemas/video_props.py` 와 TS `VideoProps.ts` 는 동일 구조 유지 — `props.json` 이 둘 사이 계약.

---

## 5. 운영 모드 매트릭스

| 모드 | privacyStatus | publishAt | 용도 |
|------|---------------|-----------|------|
| `draft` | unlisted | — | AdSense·YPP 승인 전, 사람 검수용 |
| `schedule` | private | KST 09:00 기본 | 승인 후 운영, 업로드/노출 분리 |
| `publish` | public | — | 즉시 공개 |

blog 파이프라인의 모드와 1:1 대응 — 블로그 draft 모드면 영상도 draft.

---

## 6. 실패/폴백 맵

| 실패 지점 | 1차 대응 | 2차 대응 |
|----------|---------|---------|
| Pexels asset 없음 | 단색+이미지 폴백 | 파이프라인 계속 |
| Supertonic TTS 실패 | ElevenLabs v3 | CLOVA Voice |
| faster-whisper 정렬 실패 | 파라미터 재시도 | 문장 단위 정렬 |
| Remotion 렌더 실패 | 1회 재시도 | 에스컬레이션 |
| Critic 2회 reject | — | 에스컬레이션 |
| YouTube 쿼터 초과 | 다음날 재개 플래그 | 수동 개입 |
| OAuth 토큰 만료 | refresh token 시도 | 수동 재인증 |

---

## 7. 블로그 파이프라인과의 통합 지점

```
┌──────────────────────┐        ┌──────────────────────┐
│  blog/ pipeline      │        │  video-pipeline/     │
│  (기존, LangGraph 9) │        │  (신규, LangGraph 10) │
├──────────────────────┤        ├──────────────────────┤
│  Publisher           │───►    │  BloggerAdapter      │
│    └─ Blogger API    │ state  │    └─ index.jsonl 감시│
│  Indexer             │◄─── ─► │  Indexer             │
│    └─ state/ 기록    │ 교차   │    └─ video_run_id 역참조│
└──────────────────────┘        └──────────────────────┘
```

- **트리거 체이닝**: 정기 cron 아님. manager-agent watcher 가 `blog/state/<slug>/index.jsonl` 의 신규 ok run 감지 시점에 video-pipeline spawn (사이트 단위, lock 보호). 백로그는 자동 처리 안 함 — `scripts/backfill.py` 수동만. 안티패턴 회피 배경: [[video-pipeline/docs/solutions/pattern/sol-20260426-001|docs/solutions/pattern/sol-20260426-001.md]].
- **역링크**: 영상 설명에 블로그 URL, 블로그 포스트 하단에 (추후) 영상 임베드.
- **공유 자원**: `shared/references/banned_phrases.yaml`, `agents.yaml` 일부 프롬프트 템플릿.

---

## 8. 확장 로드맵 (참고)

| Phase | 추가 요소 |
|-------|----------|
| Phase 7 | Instagram Reels Publisher (Graph API) |
| Phase 8 | 다중 사이트 지원 (health/realestate/side) |
| Phase 9 | 새 SourceAdapter (RSS, 커스텀 Markdown 드롭 폴더) |
| Phase 10 | 썸네일 A/B, 시청 지속률 피드백 루프 |
