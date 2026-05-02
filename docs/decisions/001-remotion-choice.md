# ADR 001: 영상 렌더러로 Remotion 채택

**Date**: 2026-04-23
**Status**: Accepted

## 맥락

블로그 포스트를 YouTube 롱폼(16:9) + Shorts(9:16) 영상으로 자동 변환하려면 프로그래밍 가능한 영상 합성 엔진이 필요하다. 한국어 폰트·자막 애니메이션·동일 코드로 두 해상도 지원이 핵심 요건.

## 후보 비교 (2026.04 리서치 기반)

| 후보 | 장점 | 단점 |
|------|------|------|
| **Remotion** | React 기반, 한국어 웹폰트 완벽(Pretendard/Noto), 동일 composition으로 9:16·16:9, 풍부한 템플릿, 솔로 무료 | React/TS 학습 필요, 렌더 속도 중간 |
| Revideo | Motion Canvas DX 우수 | 성숙도 낮음, 2024 launch, 프로덕션 사례 부족 |
| Motion Canvas | 애니메이션 자유도 | 배치 자동화 설계 아님 |
| Manim | 수학 explainer 강점 | 한국어 LaTeX 설정 번거로움, niche 불일치 |
| MoviePy | Python 단일 스택 | 애니메이션 빈약, v2 API 깨짐 이슈 |
| Editly | JSON 선언형 간단 | 2023 이후 유지보수 소극적 |
| FFmpeg+ASS | 경량, 서버 친화 | 복잡한 애니메이션 작성 고통 |
| SaaS(Creatomate/Shotstack) | 인프라 불필요 | 월 $49–$299, 벤더 락인 |

## 결정

**Remotion** 채택.

## 근거

1. **한국어 품질 최상**: 웹폰트 로딩 그대로 쓸 수 있어 Pretendard/Noto Sans KR 적용이 가장 쉽다 (경쟁 솔루션 대부분 CJK 폰트 별도 설정 필요).
2. **라이선스**: 솔로·소규모 팀 무료, 기업 라이선스는 향후 과제.
3. **동일 코드 두 해상도**: `<Composition>` 의 width/height 만 바꾸면 9:16/16:9 동일 로직 재사용. MoviePy·FFmpeg는 포맷별 분기 필요.
4. **생태계**: `template-tiktok`, `RayVentura/ShortGPT` 등 레퍼런스 다수 — 시작 비용 최소.
5. **Mac mini 로컬 렌더**: M-series 에서 1080p 롱폼 렌더 가능 (일 1–2개 제작 페이스에 충분).

## 트레이드오프

- Python 일변도 스택에 Node/TS 서브프로젝트가 추가됨 → `shared/remotion/` 으로 격리, Python은 `props.json` 만 쓰고 `npx remotion render` CLI 로 호출 (두 스택 결합 비용 최소화).
- 렌더 속도가 FFmpeg 직접보다 느림 → 일 1개 발행 요건에서는 비병목.
- 향후 기업 스케일로 갈 경우 Remotion Enterprise 라이선스 비용 발생 가능 (현 단계 해당 없음).

## 후속

- Phase 3에서 `shared/remotion/` 서브프로젝트 부트스트랩
- `template-tiktok` 참고해 Shorts 템플릿 먼저 구현
- Props 스키마는 TS 정의를 원본으로, Python 쪽에서 pydantic 미러링
