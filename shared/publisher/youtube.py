"""YouTube Data API v3 업로드 + 메타 보강 헬퍼.

핵심 정책
- AI 공개 의무: `status.containsSyntheticMedia=True` 강제 (YouTube 2025.5 정책)
- 기본 모드: draft = unlisted (사람 검수 후 Studio 에서 공개 전환)
- schedule 모드: private + publishAt (KST → UTC ISO8601 변환 호출자 책임)

업로드 후 부가 자동화 (publisher_node 가 호출):
- thumbnails.set       — 커스텀 썸네일 (롱폼만, 05_hero.png)
- captions.insert      — 한국어 SRT 자막 (+400 units/건)
- playlistItems.insert — site.yaml 의 youtube.playlists 자동 추가 (+50 units/건)

채널 1회성 셋업 (scripts/channel_setup.py 가 호출):
- channels.update brandingSettings — keywords / description / unsubscribed_trailer
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl",  # commentThreads.insert / captions.insert 에 필요
]

UploadMode = Literal["draft", "schedule", "publish"]

_PRIVACY_BY_MODE: dict[str, str] = {
    "draft": "unlisted",
    "schedule": "private",   # publishAt 와 결합 — YouTube 가 해당 시각에 public 전환
    "publish": "public",
}

# 설명 첫 줄 SEO 룰 — 검색 스니펫 노출 영역
SEO_FIRST_LINE_LIMIT = 155


@dataclass(frozen=True)
class UploadResult:
    video_id: str
    url: str
    privacy_status: str
    publish_at: str | None
    title: str


def _credentials(client_path: Path, token_path: Path) -> Credentials:
    creds: Credentials | None = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_path.write_text(creds.to_json())
        return creds

    flow = InstalledAppFlow.from_client_secrets_file(str(client_path), SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    token_path.write_text(creds.to_json())
    return creds


def _yt_client(client_path: Path, token_path: Path):
    return build("youtube", "v3", credentials=_credentials(client_path, token_path))


def build_metadata(
    *,
    bundle_title: str,
    bundle_tags: list[str],
    script_hook: str,
    script_body: str,
    script_cta: str,
    blog_post_url: str | None,
    variant: Literal["long", "short"],
    category_id: int,
    default_language: str,
    chapters_block: str | None = None,
) -> dict:
    """YouTube snippet 메타데이터 생성.

    - 롱폼 제목 = 블로그 원제 (이미 검증된 카피)
    - 숏폼 제목 = hook + #Shorts (60자 이내)
    - 설명 첫 줄 = 검색 스니펫 노출 영역 (≤155자, hook 그대로)
    - 챕터 블록 (롱폼 only) = 본문 미리보기와 CTA 사이에 삽입 → YouTube 가 자동 인식
    - 해시태그 5개 (이전 8개 → 노출 영향 미미, 가독성·중요도 집중)
    """
    if variant == "short":
        title = _clip(script_hook, 90)
        if "#shorts" not in title.lower():
            title = f"{title} #Shorts"
    else:
        title = _clip(bundle_title, 95)

    first_line = _clip(script_hook.strip().replace("\n", " "), SEO_FIRST_LINE_LIMIT)
    body_preview = _clip(script_body.strip(), 400)
    chapters_section = f"\n\n📌 챕터\n{chapters_block}" if chapters_block else ""
    link_block = f"\n\n▶ 관련 블로그 글: {blog_post_url}" if blog_post_url else ""
    disclaimer_block = (
        "\n\n---\n"
        "※ 면책조항\n"
        "· 본 영상의 내용은 일반적인 정보 제공 목적이며, 개별 투자·재무·법률 조언이 아닙니다.\n"
        "· 제도·정책·세제는 변경될 수 있으니 결정 전 공식 기관(국민건강보험공단·국세청 등) 확인을 권장드립니다.\n"
        "· 본 영상은 AI 기술(스크립트 생성 · 음성 합성 · 모션그래픽)로 제작되었습니다."
    )
    hashtag_block = "\n\n" + " ".join(f"#{t}" for t in bundle_tags[:5])

    description = (
        f"{first_line}\n\n{body_preview}{chapters_section}\n\n{script_cta}"
        f"{link_block}{disclaimer_block}{hashtag_block}"
    )

    tags = list(bundle_tags)
    if variant == "short":
        tags = list(dict.fromkeys([*tags, "Shorts", "쇼츠"]))

    return {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags[:30],  # YouTube 상한 500자 / 30태그
            "categoryId": str(category_id),
            "defaultLanguage": default_language,
            "defaultAudioLanguage": default_language,
        }
    }


def upload_video(
    *,
    video_path: Path,
    metadata: dict,
    mode: UploadMode,
    oauth_client_path: Path,
    oauth_token_path: Path,
    publish_at_iso: str | None = None,
    made_for_kids: bool = False,
) -> UploadResult:
    """실제 YouTube 업로드. resumable upload 사용.

    containsSyntheticMedia=True 는 항상 강제 (정책).
    publicStatsViewable=True — 좋아요/조회수 등 공개 통계 표시 (외부 노출/임베드 친화).
    """
    if mode == "schedule" and not publish_at_iso:
        raise ValueError("schedule 모드는 publish_at_iso (UTC, ISO8601) 필수")

    yt = _yt_client(oauth_client_path, oauth_token_path)

    status = {
        "privacyStatus": _PRIVACY_BY_MODE[mode],
        "selfDeclaredMadeForKids": made_for_kids,
        "containsSyntheticMedia": True,  # AI 공개 의무 — 제거 금지
        "embeddable": True,
        "publicStatsViewable": True,
        "license": "youtube",
    }
    if mode == "schedule":
        status["publishAt"] = publish_at_iso

    body = {**metadata, "status": status}

    media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True, chunksize=8 * 1024 * 1024)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        _, response = req.next_chunk()

    video_id = response["id"]
    return UploadResult(
        video_id=video_id,
        url=f"https://www.youtube.com/watch?v={video_id}",
        privacy_status=status["privacyStatus"],
        publish_at=status.get("publishAt"),
        title=metadata["snippet"]["title"],
    )


def _clip(text: str, limit: int) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def post_top_level_comment(
    *,
    video_id: str,
    channel_id: str,
    text: str,
    oauth_client_path: Path,
    oauth_token_path: Path,
) -> str:
    """영상에 채널 owner 로 최상위 댓글 작성. 반환: comment_id.

    주의: YouTube Data API v3 는 '고정(pin)' 을 직접 지원하지 않는다. 다만 채널
    소유자의 댓글은 UI 에서 자연스럽게 상단 표시되는 경향이 있음. 완전 고정은
    Studio UI 수동 작업 필요.
    """
    yt = _yt_client(oauth_client_path, oauth_token_path)
    body = {
        "snippet": {
            "channelId": channel_id,
            "videoId": video_id,
            "topLevelComment": {
                "snippet": {"textOriginal": text},
            },
        },
    }
    resp = yt.commentThreads().insert(part="snippet", body=body).execute()
    return resp["id"]


# --- 업로드 후 부가 자동화 ---


def set_thumbnail(
    *,
    video_id: str,
    image_path: Path,
    oauth_client_path: Path,
    oauth_token_path: Path,
) -> None:
    """커스텀 썸네일 등록. 권한: 채널이 thumbnails.set 자격 보유 (전화 인증 완료 후 자동 부여).

    YouTube 권장: 1280×720 JPEG/PNG, ≤2MB. 해상도 부족하면 API 오류.
    +50 units 소비.
    """
    yt = _yt_client(oauth_client_path, oauth_token_path)
    media = MediaFileUpload(str(image_path), mimetype="image/png" if image_path.suffix.lower() == ".png" else "image/jpeg")
    yt.thumbnails().set(videoId=video_id, media_body=media).execute()


def upload_caption(
    *,
    video_id: str,
    srt_path: Path,
    language: str = "ko",
    name: str = "한국어",
    oauth_client_path: Path,
    oauth_token_path: Path,
) -> str:
    """수동 자막 (SRT) 업로드. 자동 인식과 별개로 수동 자막이 노출되어 SEO 강화.

    +400 units 소비. 반환: caption_id.
    """
    yt = _yt_client(oauth_client_path, oauth_token_path)
    body = {
        "snippet": {
            "videoId": video_id,
            "language": language,
            "name": name,
            "isDraft": False,
        },
    }
    media = MediaFileUpload(str(srt_path), mimetype="application/octet-stream")
    resp = yt.captions().insert(part="snippet", body=body, media_body=media).execute()
    return resp["id"]


def add_to_playlist(
    *,
    video_id: str,
    playlist_id: str,
    oauth_client_path: Path,
    oauth_token_path: Path,
) -> str:
    """영상을 재생목록에 추가. +50 units 소비. 반환: playlist_item_id."""
    yt = _yt_client(oauth_client_path, oauth_token_path)
    body = {
        "snippet": {
            "playlistId": playlist_id,
            "resourceId": {
                "kind": "youtube#video",
                "videoId": video_id,
            },
        },
    }
    resp = yt.playlistItems().insert(part="snippet", body=body).execute()
    return resp["id"]


# --- 채널 1회성 셋업 ---


def get_channel_info(
    *,
    oauth_client_path: Path,
    oauth_token_path: Path,
) -> dict:
    """현재 OAuth 토큰의 채널 정보. brandingSettings 갱신 전 baseline 확인용."""
    yt = _yt_client(oauth_client_path, oauth_token_path)
    resp = yt.channels().list(
        part="snippet,brandingSettings,statistics",
        mine=True,
    ).execute()
    items = resp.get("items", [])
    if not items:
        raise RuntimeError("channels.list 가 비어있음 — OAuth 토큰의 채널 매핑 확인")
    return items[0]


def update_channel_branding(
    *,
    channel_id: str,
    description: str | None = None,
    keywords: list[str] | None = None,
    unsubscribed_trailer_video_id: str | None = None,
    country: str | None = None,
    oauth_client_path: Path,
    oauth_token_path: Path,
) -> dict:
    """채널 brandingSettings 부분 갱신. None 인 필드는 보존.

    YouTube API 는 부분 갱신을 지원 안 함 → 기존 값 fetch 후 머지.
    """
    yt = _yt_client(oauth_client_path, oauth_token_path)
    current = yt.channels().list(part="brandingSettings", id=channel_id).execute()
    items = current.get("items", [])
    if not items:
        raise RuntimeError(f"channel_id={channel_id} 조회 실패")
    branding = items[0].get("brandingSettings", {})
    channel_section = dict(branding.get("channel", {}))

    if description is not None:
        channel_section["description"] = description
    if keywords is not None:
        # keywords 는 공백 구분 문자열. 따옴표로 묶어 다단어 키워드 보호
        channel_section["keywords"] = " ".join(
            f'"{k}"' if " " in k else k for k in keywords
        )
    if unsubscribed_trailer_video_id is not None:
        channel_section["unsubscribedTrailer"] = unsubscribed_trailer_video_id
    if country is not None:
        channel_section["country"] = country

    body = {
        "id": channel_id,
        "brandingSettings": {**branding, "channel": channel_section},
    }
    return yt.channels().update(part="brandingSettings", body=body).execute()
