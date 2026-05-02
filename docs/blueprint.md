# Blog-to-YouTube Video Pipeline 에이전트 시스템 설계서

> 작성일: 2026-04-23
> 목적: Claude Code 구현 참조용 계획서
> 설계 방식: `blueprint` 스킬 기반

---

## 1. 작업 컨텍스트

### 배경 및 목적

기존 `blog/` 파이프라인(LangGraph DAG 9노드)이 블로그 포스트를 Blogger에 자동 발행 중. 동일 콘텐츠를 **YouTube 롱폼(5–8분, 16:9) + YouTube Shorts(30–60초, 9:16)** 두 포맷으로 자동 영상화하여 채널 유입·수익 다각화.

핵심 요구:
- 블로그 1개 → 영상 2개(롱폼·숏폼) 자동 생성
- 텍스트 + TTS 음성 + Remotion 인터랙티브 자막 기반 (실사 촬영 없음)
- 사람 검수(draft) → 승인 후 발행(publish) 흐름
- **소스 어댑터 패턴**으로 향후 블로그 외(Markdown 문서, URL, 수동 입력) 소스도 같은 파이프라인으로 처리

### 범위

- **포함**
  - `blog/sites/example-site/` 발행된 포스트 → ContentBundle 변환
  - 영상 스크립트(롱폼·숏폼) 자동 생성, Critic↔Editor 품질 검수
  - Supertonic-2 로컬 TTS 음성 생성 (실패 시 ElevenLabs/CLOVA 폴백)
  - faster-whisper 단어 단위 자막 정렬
  - Pexels API B-roll + Gemini 썸네일
  - Remotion 렌더 (16:9 롱폼 + 9:16 숏폼 동일 코드베이스)
  - YouTube Data API v3 업로드 (draft/schedule/publish 3모드)
  - AI 합성 콘텐츠 공개 토글 자동 ON
- **제외** (이번 설계 범위 밖)
  - Instagram Reels / TikTok 업로드 (Phase 7+ 별도 설계)
  - 실사 촬영·얼굴 합성·Veo/Sora 등 AI 영상 생성
  - 블로그 외 다른 사이트(health/realestate/side) — 1호 example-site만
  - 썸네일 A/B 테스트, 채널 분석 피드백 루프

### 입출력 정의

| 항목 | 내용 |
|------|------|
| **입력** | `ContentBundle` (pydantic 스키마) — `{title, body_md, tags, persona, target_platforms, source_meta}`. 1호 어댑터는 `blog/state/example-site/index.jsonl` 에서 최근 미처리 포스트 읽음 |
| **출력** | (1) `output/{run_id}/longform.mp4` (16:9, 1080p, H.264) (2) `output/{run_id}/shorts.mp4` (9:16, 1080x1920) (3) `output/{run_id}/thumbnail.png` (4) YouTube 업로드 결과 `output/{run_id}/09_publish_result.json` |
| **트리거** | (a) CLI 수동: `uv run python -m shared.pipeline.run --site example-site` (b) 이벤트 트리거: manager-agent `blog-post-watcher` (`*/10 * * * *`) 가 `blog/state/<slug>/index.jsonl` 신규 ok run 감지 시 해당 사이트 파이프라인 자동 spawn — 사이트당 lock 으로 중복 방지. 백로그(과거 미처리 ok run) 자동 처리 안 함; 따라잡기는 `scripts/backfill.py --site <slug> --count N` 수동 |

### 제약조건

- **YouTube Data API v3 쿼터**: 일 10,000 units, `videos.insert` = 1,600 units → **실질 6업로드/일 상한**. 롱폼+숏폼 동시 업로드 시 3,200 units 소비.
- **AI 공개 의무** (YouTube 2025.5 정책): 은퇴·부수입 = 금융 민감 카테고리 → 업로드 메타데이터 `altered content` 토글 강제 ON.
- **저작권**: B-roll은 Pexels Free License 한정, BGM은 YouTube Audio Library only.
- **TTS 상용 라이선스**: Supertonic-2 라이선스 확인 후 사용. XTTS v2(CPML 비상용) 사용 금지.
- **렌더 성능**: Mac mini M-series 로컬 렌더. 롱폼 1080p 약 3–8분 소요 예상.
- **한국어 폰트**: Pretendard / Noto Sans KR 번들.
- **LLM**: Gemini (blog 파이프라인과 동일 — 톤·페르소나 일관성).

### 용어 정의

| 용어 | 정의 |
|------|------|
| ContentBundle | 소스 불문 공통 입력 스키마 (영상 파이프라인의 단일 진입점) |
| Source Adapter | 외부 소스 → ContentBundle 변환 어댑터 (BloggerAdapter 1호) |
| Scene | 영상 한 단위 (3–15초, 단일 내레이션 + 단일 비주얼) |
| Long-form | 5–8분 16:9 YouTube 일반 영상 |
| Shorts | 30–60초 9:16 YouTube Shorts |
| Draft mode | 업로드 시 비공개(unlisted) 초안 저장, 사람 검수 후 publish 전환 |
| Altered content | YouTube 공개 의무 대상 합성·AI 생성 콘텐츠 플래그 |

---

## 2. 워크플로우 정의

### 전체 흐름도

```mermaid
flowchart TD
    Src[Source: Blogger index.jsonl] --> Adapter[BloggerAdapter]
    Adapter --> CB{ContentBundle}
    CB --> S1[Step 1: ScriptWriter<br/>롱폼·숏폼 2트랙 스크립트]
    S1 --> S2[Step 2: SceneBreaker<br/>씬 분해 + 비주얼 의도]
    S2 --> S3[Step 3: AssetGatherer<br/>Pexels B-roll 수집]
    S3 --> S4[Step 4: TTSNode<br/>Supertonic-2 로컬 음성]
    S4 --> S4F{TTS 실패?}
    S4F -->|예| S4B[ElevenLabs/CLOVA 폴백]
    S4F -->|아니오| S5
    S4B --> S5[Step 5: CaptionAligner<br/>faster-whisper word-level]
    S5 --> S6[Step 6: RemotionComposer<br/>props.json → render 16:9 + 9:16]
    S6 --> S7[Step 7: ThumbnailGen<br/>Gemini 이미지 + 텍스트 오버레이]
    S7 --> S8{Step 8: Critic 판정}
    S8 -->|reject & 재시도<2| S1
    S8 -->|reject & 재시도=2| ESC[에스컬레이션: 사람 검토]
    S8 -->|approve| S9[Step 9: Publisher<br/>YouTube Data API v3]
    S9 --> S10[Step 10: Indexer<br/>state 갱신 + 블로그 역링크]
    S10 --> Out[출력: mp4 × 2 + thumbnail + upload result]
```

### LLM 판단 vs 코드 처리 구분

| LLM이 직접 수행 (Gemini) | 스크립트로 처리 |
|-------------------------|----------------|
| 블로그 본문 → 영상 스크립트 각색 (롱폼·숏폼 2트랙, Hook/Body/CTA 구조) | Blogger index.jsonl 파싱 → ContentBundle 변환 |
| 씬 단위 분해 및 각 씬의 비주얼 의도 태깅 (검색 키워드 포함) | Pexels API 호출 및 다운로드, 캐시 관리 |
| 썸네일 카피(한 줄 훅) 생성 | Supertonic-2 추론, WAV 출력 |
| Critic 품질 평가 (가독성·훅 강도·길이·사실성) | faster-whisper 정렬, SRT/JSON 생성 |
| Editor 수정 지시 생성 | Remotion CLI 렌더 (`npx remotion render`) |
| 업로드 메타데이터 (제목·설명·태그·챕터) 작성 | YouTube Data API v3 resumable upload, 지수 백오프 재시도 |
| AI 공개 토글 강제 ON (규칙 기반) 아닌 **판단 근거 로깅**은 에이전트 | `altered content = true` 파라미터 고정 주입은 코드 |

### 단계별 상세

#### Step 1: ScriptWriter

- **처리 주체**: 에이전트 (Gemini 프롬프트)
- **입력**: ContentBundle (title, body_md, persona, tags)
- **처리 내용**: 롱폼(5–8분, ~1200–1800자 내레이션) + 숏폼(30–60초, ~150–250자) 2트랙 스크립트 생성. 각 트랙은 Hook → Body → CTA 구조. SSML 프로소디 힌트(강조·쉼) 포함.
- **출력**: `logs/{date}/{slug}/{run_id}/01_script.json` — `{long: {hook, body_sections[], cta}, short: {hook, body, cta}}`
- **성공 기준**: 두 트랙 모두 글자 수 범위 충족, 금지표현(`shared/references/banned_phrases.yaml` 블로그와 공유) 0건
- **검증 방법**: 규칙 기반 (글자수 + 금지표현 grep) + 스키마 검증 (pydantic)
- **실패 시 처리**: 자동 재시도 최대 2회. 2회 실패 시 에스컬레이션.

#### Step 2: SceneBreaker

- **처리 주체**: 에이전트
- **입력**: Step 1 스크립트
- **처리 내용**: 각 트랙을 씬 배열로 분해. 씬당 `{text, duration_hint_sec, visual_intent, search_keywords_en[]}`. 롱폼 20–40씬, 숏폼 3–8씬.
- **출력**: `02_scenes.json`
- **성공 기준**: 롱폼 총 duration 300–480초, 숏폼 30–60초 범위. 모든 씬이 search_keywords_en 최소 2개 보유.
- **검증 방법**: 스키마 검증 + 규칙 기반 (duration 합산)
- **실패 시 처리**: 자동 재시도 최대 1회.

#### Step 3: (제거됨 — 순수 Remotion 모션그래픽 전략 채택)

2026-04-23 결정: B-roll 외부 에셋 불필요. 모든 시각 요소는 Remotion 모션그래픽 (텍스트·숫자·아이콘·도형·그래프 애니메이션) 으로 처리. `visual_intent` 가 직접 Remotion 컴포넌트로 매핑됨. AssetGatherer 노드는 파이프라인에서 제외. 향후 실사 영상이 필요하면 Phase 8+ 에서 별도 노드로 재도입.

#### Step 4: TTSNode

- **처리 주체**: 스크립트 (`shared/tts/supertonic.py`)
- **입력**: Step 1 스크립트 (SSML 포함)
- **처리 내용**: Supertonic-2 로컬 추론 (Mac mini M-series). 트랙별 WAV 생성. 사이트 `site.yaml`의 `voice_preset` 사용.
- **출력**: `04_audio/longform.wav`, `04_audio/shorts.wav`
- **성공 기준**: WAV 길이가 스크립트 예상 duration ±15% 이내
- **검증 방법**: 규칙 기반 (ffprobe duration) + 무음 구간 체크
- **실패 시 처리**: Supertonic 예외 또는 duration 이탈 시 ElevenLabs v3 → CLOVA Voice 순차 폴백. 폴백 사용 시 로그에 명시.

#### Step 5: CaptionAligner

- **처리 주체**: 스크립트 (`scripts/align_captions.py`)
- **입력**: Step 1 텍스트 + Step 4 WAV
- **처리 내용**: faster-whisper (large-v3) forced alignment. 단어별 start/end 타임스탬프 → Remotion 자막 컴포넌트용 JSON.
- **출력**: `05_captions.json`
- **성공 기준**: 단어 커버리지 95%+ (원본 텍스트 단어 대비 정렬된 단어 비율)
- **검증 방법**: 규칙 기반 (커버리지 계산)
- **실패 시 처리**: 자동 재시도 1회 (Whisper 파라미터 조정). 실패 지속 시 문장 단위 fallback 정렬.

#### Step 6: RemotionComposer

- **처리 주체**: 스크립트 (`scripts/render_video.py` → Remotion CLI 호출)
- **입력**: Step 2–5 산출물 병합한 `props.json`
- **처리 내용**: (a) `props.json` 작성 (b) `npx remotion render LongForm16x9 --props=...` (c) 동일하게 `Shorts9x16` 렌더. 두 컴포지션은 동일 props 스키마 공유.
- **출력**: `06_render/longform.mp4`, `06_render/shorts.mp4`
- **성공 기준**: mp4 무결성 (ffprobe 성공), duration 매칭 (±2초), 해상도 (1920×1080 / 1080×1920)
- **검증 방법**: 규칙 기반 (ffprobe 메타데이터)
- **실패 시 처리**: 자동 재시도 1회. 실패 지속 시 에스컬레이션 + Remotion 로그 첨부.

#### Step 7: ThumbnailGen

- **처리 주체**: 에이전트 + 스크립트 하이브리드
- **입력**: 제목, Step 1 hook
- **처리 내용**: (a) 에이전트가 썸네일 카피 1줄 생성 (b) Gemini 이미지로 배경 생성 (c) 스크립트가 Pretendard Bold 오버레이 합성 (PIL).
- **출력**: `07_thumbnail.png` (1280×720)
- **성공 기준**: 파일 존재 + 해상도 정확
- **검증 방법**: 규칙 기반
- **실패 시 처리**: 이미지 생성 실패 시 단색 배경 + 텍스트 폴백. 파이프라인 계속.

#### Step 8: Critic ↔ Editor 루프

- **처리 주체**: 에이전트 (Critic + Editor 2개 프롬프트, 메인 에이전트가 조정)
- **입력**: Step 1 스크립트 + Step 6 샘플 프레임(첫/중간/끝)
- **처리 내용**: Critic이 10점 만점 평가 (훅 강도·가독성·길이 적합성·금지표현·페르소나 톤). 6점 미만이면 reject → Editor가 수정 지시 → Step 1로 재진입. 최대 2회.
- **출력**: `08_critic.json` — `{decision, scores, feedback}`
- **성공 기준**: decision=approve (최소 6점)
- **검증 방법**: 스키마 검증 (결정값 enum)
- **실패 시 처리**: 2회 연속 reject → 에스컬레이션 (run 중단, `logs/` 에 사람 검토 마크)

#### Step 9: Publisher

- **처리 주체**: 스크립트 (`shared/publisher/youtube.py`)
- **입력**: Step 6 mp4 × 2, Step 7 썸네일, 에이전트가 생성한 메타데이터
- **처리 내용**: YouTube Data API v3 resumable upload. `selfDeclaredMadeForKids=false`, **`altered content=true` 강제**. 운영 모드별 분기:
  - `draft`: privacyStatus=unlisted
  - `schedule`: privacyStatus=private + publishAt 설정
  - `publish`: privacyStatus=public
- **출력**: `09_publish_result.json` — `{longform_video_id, shorts_video_id, status}`
- **성공 기준**: 두 영상 모두 video_id 획득, 쿼터 소비 3,200 units 이하
- **검증 방법**: API 응답 status + video_id 존재
- **실패 시 처리**: 지수 백오프 재시도 (3회, 2s/8s/32s). `quotaExceeded` 발생 시 다음 날 재개 플래그.

#### Step 10: Indexer

- **처리 주체**: 스크립트 (`scripts/update_index.py`)
- **입력**: Step 9 결과
- **처리 내용**: `state/example-site/index.jsonl` 에 영상 run 기록 append. 블로그 포스트 역링크 (`video_run_id`) 를 blog/state 에도 교차 기록.
- **출력**: state 파일 업데이트
- **성공 기준**: JSONL 1라인 추가, 블로그 상태에 교차링크
- **검증 방법**: 스키마 검증
- **실패 시 처리**: 재시도 1회. 실패해도 영상 자체는 성공 상태 유지.

### 상태 전이

| 상태 | 전이 조건 | 다음 상태 |
|------|----------|----------|
| `queued` | 소스에서 미처리 포스트 발견 | `scripting` |
| `scripting` | Step 1–2 완료 | `media_gen` |
| `media_gen` | Step 3–5 완료 | `rendering` |
| `rendering` | Step 6–7 완료 | `reviewing` |
| `reviewing` | Step 8 approve | `publishing` |
| `reviewing` | Step 8 2회 reject | `escalated` |
| `publishing` | Step 9 성공 | `indexed` |
| `publishing` | Step 9 쿼터 초과 | `deferred` (다음 날 재시도) |
| `indexed` | Step 10 완료 | `done` |

---

## 3. 구현 스펙

### 폴더 구조

```
/Users/jb_ai/workspace/video-pipeline/
├── CLAUDE.md                              # 메인 에이전트 지침
├── README.md
├── pyproject.toml                         # uv 기반
├── /docs
│   ├── blueprint.md                       # 이 문서
│   ├── architecture.md                    # 다이어그램 + 데이터 흐름
│   ├── agent-guide.md                     # 다른 에이전트 참조용 가이드
│   ├── youtube-setup-guide.md             # 채널 생성 절차
│   └── /decisions
│       ├── 001-remotion-choice.md         # ADR
│       ├── 002-tts-supertonic.md
│       └── 003-source-adapter.md
├── /.claude
│   ├── /skills
│   │   ├── /blog-to-video-script          # Step 1 (skill-creator 필수)
│   │   ├── /scene-breaker                 # Step 2
│   │   ├── /youtube-metadata-writer       # Step 9 메타 생성
│   │   └── /video-critic                  # Step 8
│   └── /agents                            # (현 설계: 단일 에이전트)
├── /shared
│   ├── /pipeline                          # LangGraph DAG 구현
│   ├── /adapters
│   │   └── blogger.py                     # BloggerAdapter (1호)
│   ├── /schemas                           # ContentBundle, VideoSpec pydantic
│   ├── /tts                               # supertonic.py / elevenlabs.py / clova.py
│   ├── /remotion                          # Node/TS 서브프로젝트
│   │   ├── package.json
│   │   ├── /src
│   │   │   ├── Root.tsx
│   │   │   └── /compositions
│   │   │       ├── LongForm16x9.tsx
│   │   │       └── Shorts9x16.tsx
│   │   └── /public/fonts/Pretendard
│   ├── /publisher
│   │   └── youtube.py
│   ├── /references
│   │   └── banned_phrases.yaml            # blog/과 심볼릭 링크
│   └── /config
│       └── agents.yaml                    # 프롬프트·모델·온도
├── /sites
│   └── /example-site
│       ├── site.yaml                      # 페르소나, voice_preset, 채널 ID
│       ├── /prompts                       # 사이트별 오버라이드
│       ├── /secrets                       # OAuth 토큰 (gitignore)
│       └── /brand                         # 로고, 인트로/아웃트로 에셋
├── /scripts
│   ├── run.py                             # 1회 실행 엔트리
│   ├── backfill.py                        # N개 일괄
│   ├── new_site.py
│   ├── fetch_assets.py
│   ├── align_captions.py
│   ├── render_video.py
│   ├── update_index.py
│   └── youtube_oauth_setup.py
├── /output/{run_id}/                      # 최종 산출물
├── /samples
├── /assets/{cache,bgm,sfx}
├── /state/<slug>/index.jsonl
└── /logs/{date}/{slug}/{run_id}/          # 노드별 JSON
```

### CLAUDE.md 핵심 섹션 목록

- **시스템 개요**: LangGraph DAG 10노드 요약 + Source Adapter 패턴 설명
- **실행 명령**: `uv run python -m shared.pipeline.run --site example-site`, 모드 플래그
- **큐레이션 포인트 테이블**: 사람이 만지는 파일 목록 (agents.yaml, site.yaml, banned_phrases)
- **에스컬레이션 처리**: logs 해석 가이드 (critic reject 2회, 쿼터 초과 등)
- **YouTube 쿼터 관리**: 일 10k units 기준, 업로드 건수 계산 공식
- **AI 공개 의무**: 반드시 `altered content=true` 유지, 위반 시 정책 위반
- **변경 원칙 4가지** (아래 "CLAUDE.md 작성 원칙" 섹션 참조)

### 에이전트 구조

**구조 선택**: **단일 에이전트**

**선택 근거**:
- 워크플로우가 선형(10단계, 루프는 Step 8→1 한 경로)이며 단계 간 맥락 공유가 핵심 (스크립트 → 씬 → 자막 → 렌더 모두 동일 ContentBundle 맥락 필요).
- 전체 지시가 컨텍스트 윈도우의 30% 이내 (각 단계는 스킬로 캡슐화, 메인은 오케스트레이션만).
- 병렬 실행 이점 없음 (Step 3·4는 이론상 병렬이나 Pexels API·로컬 GPU 자원 공유로 체감 이득 미미).
- blog 파이프라인과 동일한 구조적 친숙도 유지.

#### 메인 에이전트 (CLAUDE.md)
- **역할**: 전체 워크플로우 오케스트레이션, Critic↔Editor 판정, 에스컬레이션 라우팅
- **담당 단계**: Step 1, 2, 7(일부), 8, 9(메타데이터 생성 부분)

### 스킬/스크립트 목록

| 이름 | 유형 | 역할 | 트리거 조건 |
|------|------|------|-----------|
| `blog-to-video-script` | 스킬 | ContentBundle → 롱폼·숏폼 2트랙 스크립트 생성 | Step 1 |
| `scene-breaker` | 스킬 | 스크립트 → 씬 배열 + 비주얼 의도 | Step 2 |
| `video-critic` | 스킬 | 영상 스크립트·프레임 품질 평가 (10점) | Step 8 |
| `youtube-metadata-writer` | 스킬 | 제목·설명·태그·챕터·챕터타임스탬프 생성 | Step 9 전처리 |
| `scripts/fetch_assets.py` | 스크립트 | Pexels API 호출 + 캐시 | Step 3 |
| `shared/tts/supertonic.py` | 스크립트 | 로컬 TTS 추론 | Step 4 |
| `shared/tts/{elevenlabs,clova}.py` | 스크립트 | 폴백 TTS | Step 4 폴백 |
| `scripts/align_captions.py` | 스크립트 | faster-whisper forced alignment | Step 5 |
| `scripts/render_video.py` | 스크립트 | Remotion CLI 래퍼 | Step 6 |
| `scripts/gen_thumbnail.py` | 스크립트 | Gemini 이미지 + PIL 오버레이 | Step 7 |
| `shared/publisher/youtube.py` | 스크립트 | YouTube Data API v3 resumable upload | Step 9 |
| `scripts/update_index.py` | 스크립트 | state JSONL + 블로그 역링크 | Step 10 |
| `shared/adapters/blogger.py` | 스크립트 | Blogger index.jsonl → ContentBundle | 입력 진입 |

### CLAUDE.md 작성 원칙

이 시스템의 CLAUDE.md는 아래 4가지 원칙을 따라 작성한다. 규칙 나열이 아닌 원칙 중심으로, 50줄 이내로 압축한다.

| 원칙 | 핵심 | 자기 검증 테스트 |
|------|------|-----------------|
| **구현 전에 생각하라** | 가정을 명시하고, 불명확하면 멈추고 물어라 | "내 가정을 명시적으로 진술했는가?" |
| **단순함 우선** | 요청한 것만 구현, 새 노드보다 프롬프트 수정 먼저 | "시니어 엔지니어가 '너무 복잡하다'고 할까?" |
| **수술적 변경** | 1개 노드만 수정, ContentBundle 스키마 유지 | "모든 변경 줄이 요청에 직접 연결되는가?" |
| **목표 중심 실행** | `--dry-run` 후 logs 비교로 검증 | "성공/실패를 객관적으로 판단할 수 있는가?" |

**트레이드오프**: 신중함 > 속도. YouTube 정책 위반(AI 공개 누락, 저작권) 은 채널 정지로 이어지므로, 작업 축소 판단에 보수적으로 편향.

**이 가이드라인이 잘 작동하고 있다면:**
- Critic 평균 점수 7점 이상 안정 유지
- 에스컬레이션 주 1건 미만
- 새 소스 어댑터 추가가 파이프라인 코드 수정 없이 완료
- 쿼터 초과 없이 일 1영상 세트(롱+숏) 꾸준 발행

> 상세 원칙은 `/Users/jb_ai/workspace/tools/meta-skills/.claude/skills/blueprint/references/design-principles.md` › "CLAUDE.md / AGENTS.md 작성 원칙" 참조.

### 스킬 생성 규칙

> 이 설계서에 정의된 모든 스킬은 구현 시 반드시 `skill-creator` 스킬(`/skill-creator`)을 사용하여 생성할 것.
> 직접 SKILL.md를 수동 작성하지 말 것 — 규격 불일치 및 트리거 실패의 원인이 됨.

skill-creator가 보장하는 규격:
1. SKILL.md frontmatter (`name`, `description`) 필수 필드 준수
2. `description`의 트리거 정확도 최적화 (eval 기반 optimization loop)
3. 폴더 구조 (`SKILL.md` + `scripts/` + `references/`) 규격 준수
4. Progressive disclosure: SKILL.md 본문 500줄 이내, 대용량 참조는 `references/`로 분리
5. 테스트 프롬프트 실행 및 품질 검증 완료

### 주요 산출물 파일

| 파일 | 형식 | 생성 단계 | 용도 |
|------|------|----------|------|
| `logs/{date}/{slug}/{run_id}/01_script.json` | JSON | Step 1 | 롱·숏 스크립트 원본 |
| `logs/.../02_scenes.json` | JSON | Step 2 | 씬 분해 결과 |
| `logs/.../03_assets.json` | JSON | Step 3 | Pexels 다운로드 매핑 |
| `logs/.../04_audio/*.wav` | WAV | Step 4 | TTS 결과 |
| `logs/.../05_captions.json` | JSON | Step 5 | word-level 타임스탬프 |
| `logs/.../06_render/*.mp4` | MP4 | Step 6 | 최종 영상 (롱+숏) |
| `logs/.../07_thumbnail.png` | PNG | Step 7 | 썸네일 |
| `logs/.../08_critic.json` | JSON | Step 8 | 품질 평가 |
| `logs/.../09_publish_result.json` | JSON | Step 9 | YouTube 업로드 결과 |
| `output/{run_id}/` | 폴더 | 최종 | 배포용 복사본 |
| `state/<slug>/index.jsonl` | JSONL | Step 10 | run 이력 + 블로그 역링크 |

### 검증 체크리스트

- [x] 모든 단계에 성공 기준 / 검증 방법 / 실패 시 처리가 있다
- [x] LLM 판단 vs 코드 처리 구분 표가 채워져 있다
- [x] `CLAUDE.md 작성 원칙` 섹션이 4원칙 + 자기 검증 테스트 + 트레이드오프 + 성공 지표를 포함한다
- [x] `스킬 생성 규칙` 섹션이 있고 `skill-creator`를 명시한다
- [x] 에이전트 구조가 단일/멀티 중 하나로 명시되어 있다
- [x] 표와 섹션에 `TBD` 같은 미완성 표기가 남아 있지 않다

### 설계서 유지보수

- **경미한 변경** (파라미터, 파일명): 설계서 업데이트 없이 코드만
- **구조적 변경** (단계 추가/삭제): 설계서 해당 섹션 업데이트 + `### 변경 이력` 기록
- **범위 변경** (새 소스 어댑터, 새 플랫폼 업로드): 새 blueprint 작성 또는 본 설계서 재검토

### 변경 이력

| 날짜 | 변경 내용 | 이유 |
|------|----------|------|
| 2026-04-23 | 초안 작성 | Phase 0 설계 |
| 2026-04-23 | Step 3 AssetGatherer(Pexels B-roll) 제거, 노드 수 10→9 | 사용자 의도와 불일치. Remotion 순수 모션그래픽 전용으로 단순화 |
