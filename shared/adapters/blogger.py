"""Blogger Adapter — blog/ 파이프라인이 생성한 포스트를 ContentBundle로 변환.

소스:
- blog/state/<slug>/index.jsonl  : run 이력 (run_id, title, status, post_id, ...)
- blog/logs/<date>/<slug>/<run_id>/07_final.md       : 본문 markdown
- blog/logs/<date>/<slug>/<run_id>/07_final_meta.json: 제목·태그·메타

처리 규칙:
1. status=='ok' 인 run 만 후보
2. video-pipeline/state/<slug>/index.jsonl 에 기록된 run_id 는 건너뜀
3. 가장 최근 미처리 run 1개 반환 (없으면 None)
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Iterator
from urllib.parse import urlsplit, urlunsplit

import yaml

from ..schemas import ContentBundle

BLOG_ROOT = Path("/Users/jb_ai/workspace/blog")
VIDEO_ROOT = Path(__file__).resolve().parents[2]


def _rewrite_host(post_url: str | None, base: str | None) -> str | None:
    if not post_url or not base:
        return post_url
    src = urlsplit(post_url)
    target = urlsplit(base)
    if not target.netloc:
        return post_url
    return urlunsplit((target.scheme or src.scheme, target.netloc, src.path, src.query, src.fragment))


class BloggerAdapter:
    def __init__(self, site_slug: str):
        self.site_slug = site_slug
        self.blog_state = BLOG_ROOT / "state" / site_slug / "index.jsonl"
        self.blog_logs_root = BLOG_ROOT / "logs"
        self.video_state_dir = VIDEO_ROOT / "state" / site_slug
        self.video_state_dir.mkdir(parents=True, exist_ok=True)
        self.video_state = self.video_state_dir / "index.jsonl"
        self.site_yaml = VIDEO_ROOT / "sites" / site_slug / "site.yaml"

    # ---- state helpers ----

    def _processed_run_ids(self) -> set[str]:
        if not self.video_state.exists():
            return set()
        ids: set[str] = set()
        with self.video_state.open() as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                    if rec.get("source_run_id"):
                        ids.add(rec["source_run_id"])
                except json.JSONDecodeError:
                    continue
        return ids

    def _iter_blog_runs(self) -> Iterator[dict]:
        if not self.blog_state.exists():
            raise FileNotFoundError(f"블로그 state 파일 없음: {self.blog_state}")
        with self.blog_state.open() as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue

    # ---- content loading ----

    def _find_log_dir(self, run_id: str) -> Path | None:
        for date_dir in sorted(self.blog_logs_root.iterdir(), reverse=True):
            if not date_dir.is_dir():
                continue
            candidate = date_dir / self.site_slug / run_id
            if candidate.exists():
                return candidate
        return None

    def _load_site_config(self) -> dict:
        if not self.site_yaml.exists():
            raise FileNotFoundError(f"site.yaml 없음: {self.site_yaml}")
        return yaml.safe_load(self.site_yaml.read_text())

    # ---- public API ----

    def next_unprocessed(self) -> ContentBundle | None:
        processed = self._processed_run_ids()
        site_cfg = self._load_site_config()

        ok_runs = [r for r in self._iter_blog_runs() if r.get("status") == "ok"]
        ok_runs.sort(key=lambda r: r.get("ran_at", ""), reverse=True)

        for run in ok_runs:
            run_id = run["run_id"]
            if run_id in processed:
                continue
            log_dir = self._find_log_dir(run_id)
            if log_dir is None:
                continue
            body_path = log_dir / "07_final.md"
            meta_path = log_dir / "07_final_meta.json"
            if not (body_path.exists() and meta_path.exists()):
                continue

            body_md = body_path.read_text()
            meta = json.loads(meta_path.read_text())

            return ContentBundle(
                source_id=f"blog:{self.site_slug}:{run_id}",
                title=meta.get("title") or run.get("title", ""),
                body_md=body_md,
                tags=meta.get("tags", []) or run.get("keyword", "").split(),
                persona=site_cfg.get("persona", ""),
                target_platforms=["youtube_long", "youtube_shorts"],
                source_meta={
                    "blog_run_id": run_id,
                    "blog_post_id": run.get("post_id"),
                    "blog_post_url": _rewrite_host(run.get("post_url"), site_cfg.get("blog_url_base")),
                    "blog_published_at": run.get("published_at"),
                    "blog_ran_at": run.get("ran_at"),
                    "blog_keyword": run.get("keyword"),
                    "blog_category_slug": run.get("category_slug"),
                    "blog_log_dir": str(log_dir),
                },
                voice_preset=site_cfg.get("voice_preset", "supertonic/default"),
                site_slug=self.site_slug,
            )
        return None

    def mark_processed(self, source_run_id: str, video_run_id: str, status: str = "queued") -> None:
        record = {
            "video_run_id": video_run_id,
            "source_run_id": source_run_id,
            "status": status,
            "marked_at": datetime.utcnow().isoformat() + "Z",
        }
        with self.video_state.open("a") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
