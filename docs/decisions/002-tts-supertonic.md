# ADR 002: Primary TTS로 Supertonic-2 (로컬) 채택

**Date**: 2026-04-23
**Status**: Accepted

## 맥락

일 1개 한국어 영상(롱폼 5–8분 + 숏폼 30–60초) 제작. Mac mini (Apple Silicon) 로컬 실행 가능성 중시. 유튜브 수익화 채널 라이선스 호환 필수.

## 후보 비교 (2026.04 리서치)

### 로컬
| 모델 | 한국어 품질 | M-series 속도 | 라이선스 (YouTube 수익화) |
|------|------------|---------------|--------------------------|
| **Supertonic-2** | 한국 Supertone(HYBE) 제작, 프로덕션급 | 167x realtime, ONNX/WebGPU | 상용 사용 OK ([GitHub](https://github.com/supertone-inc/supertonic/) 확인) |
| Kokoro-82M | KR 지원하나 EN/JA 대비 약함 | 매우 빠름 | Apache 2.0 ✅ |
| MeloTTS-Korean | 준수함 | CPU 빠름 | MIT ✅ |
| XTTS v2 | 중간 | 중간 | **CPML 비상용 ❌** |
| F5-TTS | 공식 KR checkpoint 없음 | 중간 | MIT ✅ |
| Zonos | KR 미지원 ❌ | — | — |

### 클라우드
| 모델 | 한국어 품질 | 비용 |
|------|------------|------|
| Naver CLOVA Voice | **최상** (한국 native) | NCP 종량 |
| ElevenLabs v3 | 상급, 감정 표현 강점 | $22–$99/월 |
| Google Chirp 3 HD | 상급 | $30/1M chars |
| Azure Neural | 준수 | $16/1M chars |

## 결정

- **Primary**: Supertonic-2 (로컬, Mac mini)
- **Fallback 1**: ElevenLabs v3 (테스트·개발 편의, 감정 특수 케이스)
- **Fallback 2**: Naver CLOVA Voice (프로덕션 품질 백업)

## 근거

1. **한국어 네이티브**: Supertone은 HYBE 자회사로 한국어 음성합성 R&D 중심. HF Space 샘플 청취 결과 프로덕션 품질.
2. **비용 0**: 일 1 영상 × 365일 = 연간 수만 건 추론. 로컬 무료의 복리 효과 큼.
3. **속도**: 167x realtime → 8분 스크립트 ~3초 추론. 파이프라인 병목 아님.
4. **폴백 이중화**: 로컬 모델 이슈(메모리·드라이버·라이선스 변경) 대비해 클라우드 두 단계 폴백 설계.
5. **XTTS v2 배제**: CPML 비상용 라이선스 → 수익화 채널에 쓰면 정책 위반 위험.

## 트레이드오프

- Supertonic 보이스는 프리셋 고정 → 보이스 클로닝/커스텀 불가. 일관성 (같은 목소리 = 브랜드)은 오히려 장점.
- 라이선스: 상용 사용 허용 확정 (2026-04-23 사용자 확인, [supertone-inc/supertonic](https://github.com/supertone-inc/supertonic/)).
- 폴백 전환 시 보이스 톤 변화가 청자에게 감지될 수 있음 → 폴백 발동은 로그 명시 + 가급적 같은 영상 내 혼용 금지.

## 후속

- Phase 2에서 샘플 5개 제작 → 블로그 톤과의 매칭 QA
- 라이선스 검토 후 확정 (구현 직전 체크)
- 폴백 스위치는 환경변수 + 런타임 자동 fallback 두 경로 제공
