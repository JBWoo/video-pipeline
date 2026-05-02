"""CLI 엔트리: 1회 파이프라인 실행.

Phase 1 스모크 테스트: BloggerAdapter → ScriptWriter 까지만.
이후 Phase 에서 다음 노드들 순차 추가.
"""
from __future__ import annotations

import json
import secrets
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import typer
import yaml
from dotenv import load_dotenv
from rich.console import Console

from ..adapters import BloggerAdapter
from .nodes import (
    critic_node,
    hero_image_node,
    publisher_node,
    render_node,
    script_writer,
    tts_node,
)

# Discord 알림: 2026-05-01 부터 manager-agent pollVideoDrafts 대신 이 프로세스에서 직접 webhook 호출.
from ..platforms.discord import (
    notify_video_publish,
    notify_video_escalated,
    notify_video_failed,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
LOGS_ROOT = REPO_ROOT / "logs"

app = typer.Typer(add_completion=False)
console = Console()


def _new_run_id() -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    return f"{ts}_{secrets.token_hex(3)}"


def _mark_failed(run_dir: Path, run_id: str, bundle, mode: str, dry_run: bool, step: str, error: str) -> None:
    """파이프라인 실패 상태 기록 + Discord webhook."""
    (run_dir / "state.json").write_text(json.dumps({
        "run_id": run_id,
        "status": "failed",
        "failed_at_step": step,
        "error": error[:1000],
        "mode": mode,
        "dry_run": dry_run,
        "source_id": bundle.source_id,
    }, ensure_ascii=False, indent=2))
    try:
        site_slug = getattr(bundle, "site_slug", None) or run_dir.parent.name
        notify_video_failed(site_slug=site_slug, run_id=run_id, step=step, error=error)
    except Exception:
        pass


def _run_dir(site_slug: str, run_id: str) -> Path:
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    path = LOGS_ROOT / date_str / site_slug / run_id
    path.mkdir(parents=True, exist_ok=True)
    return path


@app.command()
def main(
    site: str = typer.Option(..., "--site", help="사이트 slug"),
    dry_run: bool = typer.Option(False, "--dry-run", help="렌더·업로드 없이 스크립트까지만"),
    mode: str = typer.Option("draft", "--mode", help="draft | schedule | publish"),
) -> None:
    load_dotenv(REPO_ROOT / ".env")

    adapter = BloggerAdapter(site)
    bundle = adapter.next_unprocessed()
    if bundle is None:
        console.print("[yellow]처리할 미처리 블로그 포스트 없음[/yellow]")
        raise typer.Exit(code=0)

    run_id = _new_run_id()
    run_dir = _run_dir(site, run_id)
    console.print(f"[green]▶ run_id:[/green] {run_id}")
    console.print(f"[green]▶ source:[/green] {bundle.source_id}")
    console.print(f"[green]▶ title :[/green] {bundle.title}")
    console.print(f"[green]▶ logs  :[/green] {run_dir}")

    (run_dir / "00_content_bundle.json").write_text(
        bundle.model_dump_json(indent=2)
    )

    # site.yaml 의 critic.max_retries (Editor 자동 수정 루프 횟수). 기본 2.
    site_yaml_path = REPO_ROOT / "sites" / site / "site.yaml"
    site_cfg = yaml.safe_load(site_yaml_path.read_text())
    max_retries = int((site_cfg.get("critic") or {}).get("max_retries", 2))
    max_attempts = max_retries + 1  # 초기 1회 + 재시도 N회

    # --- Step 1+1.5: ScriptWriter ↔ Critic 루프 (max_retries 만큼 자동 수정) ---
    revision_context: dict | None = None
    script = None
    critic_result: dict | None = None
    revision_history: list[dict] = []

    for attempt_no in range(1, max_attempts + 1):
        label_suffix = "" if attempt_no == 1 else f" (재시도 {attempt_no - 1}/{max_retries})"
        console.print(f"\n[cyan]Step 1/6: ScriptWriter{label_suffix}[/cyan]")
        try:
            script = script_writer(bundle, run_dir, revision_context=revision_context)
        except Exception as e:
            console.print(f"[red]ScriptWriter 실패: {e}[/red]")
            raise typer.Exit(code=1)

        # 시도별 산출물 보존 (01_script.json 은 최신본 = critic_node 가 읽음)
        shutil.copyfile(run_dir / "01_script.json", run_dir / f"01_script_v{attempt_no}.json")

        console.print(f"  ✓ 롱폼  hook: {script.long.hook[:40]}...")
        console.print(f"  ✓ 롱폼 scenes: {len(script.long.scenes)}")
        for i, s in enumerate(script.shorts):
            console.print(f"  ✓ 숏폼{i} hook: {s.hook[:40]}... ({len(s.scenes)}씬)")

        (run_dir / "state.json").write_text(json.dumps({
            "run_id": run_id,
            "status": "scripting_done",
            "attempt_no": attempt_no,
            "max_attempts": max_attempts,
            "mode": mode,
            "dry_run": dry_run,
            "source_id": bundle.source_id,
        }, ensure_ascii=False, indent=2))

        console.print(f"\n[cyan]Step 2/6: Critic{label_suffix}[/cyan]")
        try:
            critic_result = critic_node(bundle, script, run_dir)
        except Exception as e:
            console.print(f"[red]Critic 실패: {e}[/red]")
            _mark_failed(run_dir, run_id, bundle, mode, dry_run, step="Critic", error=str(e))
            raise typer.Exit(code=1)

        shutil.copyfile(run_dir / "08_critic.json", run_dir / f"08_critic_v{attempt_no}.json")
        revision_history.append({
            "attempt_no": attempt_no,
            "decision": critic_result["decision"],
            "overall_score": critic_result.get("overall_score"),
            "reasons": critic_result.get("reasons", [])[:5],
        })

        if critic_result["decision"] == "approve":
            if attempt_no > 1:
                console.print(f"  [green]✓ 재시도 {attempt_no - 1}회 만에 통과[/green]")
            break

        # reject — 재시도 가능 여부
        if attempt_no < max_attempts:
            console.print(
                f"  [yellow]⚠ reject (score={critic_result.get('overall_score')}) "
                f"→ Editor 루프로 자동 수정 시도 ({attempt_no}/{max_retries})[/yellow]"
            )
            revision_context = {
                "previous_script": json.loads((run_dir / "01_script.json").read_text()),
                "critic_result": critic_result,
                "attempt_no": attempt_no + 1,
            }
            continue

        # 최종 reject — 에스컬레이션
        (run_dir / "state.json").write_text(json.dumps({
            "run_id": run_id,
            "status": "escalated",
            "mode": mode,
            "dry_run": dry_run,
            "source_id": bundle.source_id,
            "critic_score": critic_result.get("overall_score"),
            "critic_reasons": critic_result.get("reasons", []),
            "attempts": attempt_no,
            "max_attempts": max_attempts,
            "revision_history": revision_history,
        }, ensure_ascii=False, indent=2))
        try:
            notify_video_escalated(
                site_slug=getattr(bundle, "site_slug", None) or site,
                run_id=run_id,
                critic_score=critic_result.get("overall_score"),
                critic_reasons=critic_result.get("reasons", []),
                attempts=attempt_no,
            )
        except Exception:
            pass
        console.print(
            f"\n[red]✗ Critic reject ({attempt_no}회 시도, 마지막 score={critic_result.get('overall_score')}) "
            f"→ escalate. 08_critic_v*.json 확인.[/red]"
        )
        raise typer.Exit(code=2)

    assert script is not None and critic_result is not None  # 루프 보장

    # --- Step 2.5: Hero Image (Gemini 2.5 Flash Image) ---
    console.print("\n[cyan]Step 3/6: HeroImage[/cyan]")
    try:
        hero_image_node(bundle, script, run_dir)
    except Exception as e:
        console.print(f"[yellow]HeroImage 실패 (무시 — 배경 이미지 없이 진행): {e}[/yellow]")

    # --- Step 3: TTS ---
    console.print("\n[cyan]Step 4/6: TTS (Supertonic)[/cyan]")
    try:
        audio_meta = tts_node(bundle, script, run_dir)
    except Exception as e:
        console.print(f"[red]TTS 실패: {e}[/red]")
        _mark_failed(run_dir, run_id, bundle, mode, dry_run, step="TTS", error=str(e))
        raise typer.Exit(code=1)

    long_dur = audio_meta["tracks"]["long"]["total_duration_sec"]
    shorts_meta = audio_meta["tracks"]["shorts"]
    shorts_summary = ", ".join(
        f"short_{i} {m['total_duration_sec']}s" for i, m in enumerate(shorts_meta)
    )
    console.print(f"  ✓ long 총 {long_dur}s · {shorts_summary}")

    (run_dir / "state.json").write_text(json.dumps({
        "run_id": run_id,
        "status": "audio_done",
        "mode": mode,
        "dry_run": dry_run,
        "source_id": bundle.source_id,
    }, ensure_ascii=False, indent=2))

    # --- Step 3: Render (Remotion) ---
    console.print("\n[cyan]Step 5/6: RemotionComposer[/cyan]")
    try:
        rendered = render_node(bundle, run_dir, only="all")
    except Exception as e:
        console.print(f"[red]Render 실패: {e}[/red]")
        _mark_failed(run_dir, run_id, bundle, mode, dry_run, step="Render", error=str(e))
        raise typer.Exit(code=1)
    console.print(f"  ✓ long:   {rendered.get('long')}")
    for i, p in enumerate(rendered.get("shorts", [])):
        console.print(f"  ✓ short_{i}: {p}")

    (run_dir / "state.json").write_text(json.dumps({
        "run_id": run_id,
        "status": "rendered",
        "mode": mode,
        "dry_run": dry_run,
        "source_id": bundle.source_id,
    }, ensure_ascii=False, indent=2))

    if dry_run:
        console.print("\n[yellow]--dry-run: 렌더까지. 업로드 스킵.[/yellow]")
        return

    # --- Step 4: Publisher (YouTube) ---
    console.print(f"\n[cyan]Step 6/6: Publisher ({mode})[/cyan]")
    try:
        publish_result = publisher_node(bundle, script, rendered, run_dir, mode=mode)  # type: ignore[arg-type]
    except Exception as e:
        console.print(f"[red]Publisher 실패: {e}[/red]")
        _mark_failed(run_dir, run_id, bundle, mode, dry_run, step="Publisher", error=str(e))
        raise typer.Exit(code=1)

    (run_dir / "state.json").write_text(json.dumps({
        "run_id": run_id,
        "status": "published",
        "mode": mode,
        "dry_run": dry_run,
        "source_id": bundle.source_id,
        "video_ids": {
            "long": (publish_result.get("long") or {}).get("video_id"),
            "shorts": [s["video_id"] for s in (publish_result.get("shorts") or [])],
        },
    }, ensure_ascii=False, indent=2))

    adapter.mark_processed(
        source_run_id=bundle.source_meta.get("blog_run_id", ""),
        video_run_id=run_id,
        status="published",
    )
    n_videos = (1 if publish_result.get("long") else 0) + len(publish_result.get("shorts", []))
    console.print(f"\n[green]✓ 완료 — {n_videos} 영상 업로드 ({mode})[/green]")

    try:
        notify_video_publish(
            site_slug=getattr(bundle, "site_slug", None) or site,
            run_id=run_id,
            mode=mode,
            long_video_id=(publish_result.get("long") or {}).get("video_id"),
            short_video_ids=[s.get("video_id") for s in (publish_result.get("shorts") or []) if s.get("video_id")],
            title=getattr(bundle, "title", None),
        )
    except Exception:
        pass


if __name__ == "__main__":
    app()
