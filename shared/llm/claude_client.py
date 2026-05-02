"""Claude client — `claude` CLI subprocess 래퍼.

Anthropic SDK/API 대신 Claude Code 구독 인증(OAuth 로그인 세션)을 재사용한다.
Critic 등 ScriptWriter(Gemini) 와 다른 모델 패밀리가 필요한 노드에서 사용.

--bare 는 키체인/OAuth 를 건너뛰어 ANTHROPIC_API_KEY 가 필수가 되므로 사용하지
않는다. 일반 모드 + --no-session-persistence 조합으로 로그인 세션 재사용.
--output-format json 으로 result 필드만 파싱.
"""
from __future__ import annotations

import json
import re
import subprocess
from typing import Any

CLAUDE_BIN = "claude"


class ClaudeError(Exception):
    pass


def generate(
    prompt: str,
    model: str = "haiku",
    system: str | None = None,
    temperature: float = 0.4,  # CLI 미지원 — 인터페이스 호환용
    max_tokens: int = 4096,     # CLI 미지원 — 인터페이스 호환용
    timeout: int = 300,
) -> str:
    """프롬프트 → 텍스트. 실패 시 ClaudeError."""
    _ = temperature, max_tokens  # 서명 호환
    cmd: list[str] = [
        CLAUDE_BIN,
        "-p",
        "--model", model,
        "--output-format", "json",
        "--no-session-persistence",
    ]
    if system:
        cmd.extend(["--append-system-prompt", system])

    try:
        proc = subprocess.run(
            cmd,
            input=prompt,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as e:
        raise ClaudeError(f"claude CLI timeout ({timeout}s)") from e

    if proc.returncode != 0:
        raise ClaudeError(
            f"claude CLI exit {proc.returncode}: {(proc.stderr or proc.stdout)[:500]}"
        )

    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as e:
        raise ClaudeError(f"invalid CLI JSON output: {proc.stdout[:200]}") from e

    if data.get("is_error"):
        raise ClaudeError(f"claude CLI error: {data.get('result', '')[:300]}")

    text = data.get("result", "")
    if not text:
        raise ClaudeError(f"empty result: {str(data)[:200]}")
    return text


def generate_json(
    prompt: str,
    model: str = "haiku",
    system: str | None = None,
    temperature: float = 0.2,
    max_tokens: int = 4096,
) -> Any:
    json_system = (system or "") + "\n\n반드시 단일 JSON 객체로만 답하라. 설명 문장 금지."
    raw = generate(
        prompt=prompt,
        model=model,
        system=json_system.strip(),
        temperature=temperature,
        max_tokens=max_tokens,
    )
    # CLI 응답엔 마크다운 코드펜스가 섞여있을 수 있음
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```\s*$", "", raw.strip(), flags=re.M)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}|\[.*\]", cleaned, re.S)
        if m:
            return json.loads(m.group(0))
        raise ClaudeError(f"invalid json: {cleaned[:200]}")
