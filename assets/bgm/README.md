# bgm/

Background music tracks (gitignored from public repo for copyright safety).

## Setup

본인이 사용 권한을 가진 BGM 파일을 이 디렉토리에 두고, `sites/<slug>/site.yaml` 의 `bgm_files` 목록을 갱신하세요.

추천 소스:
- [YouTube Audio Library](https://studio.youtube.com/channel/UC/music) — YouTube 업로드 한정 무료
- [Pixabay Music](https://pixabay.com/music/) — Royalty-free
- [Free Music Archive](https://freemusicarchive.org/) — Creative Commons

## 권장 패턴

- 5~10 트랙 큐레이션 → run_id 해시로 로테이션 (템플릿 동일성 회피)
- 길이는 5분+ (영상 길이 커버용 — 자동 페이드)
- BPM 80~110 (음성 위 깔리는 백그라운드)
