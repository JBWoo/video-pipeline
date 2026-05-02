"""Gemini client (blog/shared/llm/gemini_client.py 와 동일 패턴).

단일 책임: 재시도·폴백이 포함된 Gemini 호출 래퍼.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

import google.generativeai as genai


class GeminiError(Exception):
    pass


_configured = False


def _ensure_configured() -> None:
    global _configured
    if _configured:
        return
    key = os.environ.get("GOOGLE_API_KEY")
    if not key:
        raise GeminiError("GOOGLE_API_KEY not set")
    genai.configure(api_key=key)
    _configured = True


_FALLBACKS = {
    "gemini-2.5-pro": "gemini-2.5-flash",
    "gemini-2.5-flash": "gemini-2.5-flash-lite",
}


def generate(
    prompt: str,
    model: str = "gemini-2.5-flash",
    system: str | None = None,
    json_mode: bool = False,
    temperature: float = 0.7,
) -> str:
    _ensure_configured()
    cfg: dict[str, Any] = {"temperature": temperature}
    if json_mode:
        cfg["response_mime_type"] = "application/json"
    tried: list[str] = []
    current: str | None = model
    while current:
        tried.append(current)
        try:
            m = genai.GenerativeModel(model_name=current, system_instruction=system)
            resp = m.generate_content(prompt, generation_config=cfg)
            text = resp.text
            if not text:
                raise GeminiError("empty response")
            return text
        except Exception as e:
            msg = str(e)
            if any(s in msg for s in ("503", "429", "high demand", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "Timeout of")) and _FALLBACKS.get(current):
                current = _FALLBACKS[current]
                continue
            raise GeminiError(f"{msg} (tried: {tried})") from e
    raise GeminiError(f"all fallbacks exhausted: {tried}")


def generate_json(
    prompt: str,
    model: str = "gemini-2.5-flash",
    system: str | None = None,
    temperature: float = 0.4,
) -> Any:
    raw = generate(prompt, model=model, system=system, json_mode=True, temperature=temperature)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}|\[.*\]", raw, re.S)
        if m:
            return json.loads(m.group(0))
        raise GeminiError(f"invalid json: {raw[:200]}")
