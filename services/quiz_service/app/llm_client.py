from __future__ import annotations

import asyncio
import os

import httpx


class LLMConfigError(RuntimeError):
    pass


def _api_key() -> str:
    key = os.environ.get("LLM_API_KEY", "").strip()
    if not key:
        raise LLMConfigError("LLM_API_KEY is not set")
    return key


async def chat_completion(*, system: str, user: str, timeout: float = 90.0) -> str:
    """
    OpenAI-compatible chat completions (Groq, OpenAI, etc.).
    One automatic retry on transient failures.
    """
    base = os.environ.get("LLM_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
    url = f"{base}/chat/completions"
    model = os.environ.get("LLM_MODEL", "llama-3.3-70b-versatile")
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.25,
    }
    headers = {
        "Authorization": f"Bearer {_api_key()}",
        "Content-Type": "application/json",
    }

    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                r = await client.post(url, headers=headers, json=payload)
                r.raise_for_status()
                data = r.json()
                content = data["choices"][0]["message"]["content"]
                if not isinstance(content, str):
                    raise ValueError("empty or invalid LLM content")
                return content
        except (httpx.HTTPError, KeyError, ValueError) as e:
            last_exc = e
            if attempt == 0:
                await asyncio.sleep(0.6)
                continue
            raise
    assert last_exc is not None
    raise last_exc
