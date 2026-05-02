# ADR 003: Source Adapter 패턴 채택 (파이프라인 독립 에이전트화)

**Date**: 2026-04-23
**Status**: Accepted

## 맥락

1호 소스는 `blog/` 파이프라인이 생성한 Blogger 포스트지만, 향후 (a) 수동 Markdown 드롭 (b) 외부 URL (c) 다른 블로그 플랫폼 (d) LLM 직접 생성 콘텐츠 등 다양한 소스를 같은 영상 파이프라인으로 처리할 가능성이 높다.

초기에 블로그에 강결합되면 나중에 분리 비용이 크다.

## 결정

**영상 파이프라인은 소스를 전혀 모르게 한다.** 모든 소스는 `ContentBundle` 이라는 pydantic 스키마를 생성하는 Adapter 를 거쳐야 파이프라인 진입 가능.

```
외부 소스 ──► [Source Adapter] ──► ContentBundle ──► [Video Pipeline]
                     ↑                                       ↑
            소스별 변환 로직                        소스 불문 동일 동작
```

## 근거

1. **확장성**: 새 소스 추가 = Adapter 1개 작성. 파이프라인 코드 0 수정.
2. **테스트성**: 수동 ContentBundle 주입으로 파이프라인 단위 테스트 가능 (실제 블로그 없어도).
3. **관심사 분리**: "블로그 감시 로직" 과 "영상 만들기 로직" 이 섞이면 둘 다 오염. Adapter 계층이 방화벽.
4. **에이전트화**: 영상 파이프라인을 독립 에이전트로 재사용 — manager-agent, lectures 등 다른 워크스페이스 프로젝트에서도 호출 가능.

## ContentBundle 스키마 (계약)

```python
class ContentBundle(BaseModel):
    source_id: str                  # 고유 ID ("blog:slug:post-id" 형식 권장)
    title: str
    body_md: str                    # 본문 markdown
    tags: list[str]
    persona: str                    # 톤 지시
    target_platforms: list[str]     # ["youtube_long", "youtube_shorts"]
    source_meta: dict               # 어댑터별 자유 필드 (URL, 발행일 등)
    voice_preset: str
    site_slug: str
```

## 초기 어댑터

- `BloggerAdapter`: `blog/state/<slug>/index.jsonl` 감시 → 미처리 포스트 pop → ContentBundle 반환
- `ManualAdapter` (최소 구현): CLI 인자로 markdown 파일 경로 받음 (디버그·테스트 용)

## 트레이드오프

- 초기 오버헤드: 바로 blog/ 에 통합하면 더 빠르지만, 6개월 뒤 분리 비용 > 지금 오버헤드.
- ContentBundle 스키마 변경 비용: 모든 어댑터에 영향. → 필드 추가는 optional 기본값으로, 제거는 지양.

## 후속

- Phase 1에서 BloggerAdapter + ManualAdapter 2개 구현
- Phase 7+ 에서 새 소스 추가 시 본 ADR 참조, 스키마 변경 시 새 ADR 작성
