"""One adapter for every OpenAI-compatible chat completions endpoint, plus the mock for demos and tests."""
import re
from pathlib import Path

import httpx

from app.config import get_settings
from app.services import mock_llm

transport: httpx.BaseTransport | None = None  # tests put a fake network here


class LLMError(Exception):
    """The provider did not give a usable answer. The message contains no prompt or student data."""


def render(folder: str, version: str, values: dict[str, str]) -> tuple[str, str]:
    """Load a prompt template and fill it in. Returns the system and the user message."""
    text = (Path(get_settings().prompts_dir) / folder / f"{version}.md").read_text(encoding="utf-8")
    system, user = text.removeprefix("# System\n").split("\n# User\n")

    def fill(part: str) -> str:  # one pass, so a value that contains {{name}} is not filled in again
        return re.sub(r"\{\{(\w+)\}\}", lambda match: values[match[1]], part).strip()

    return fill(system), fill(user)


def model_name() -> str:
    settings = get_settings()
    return mock_llm.NAME if settings.llm_provider == "mock" else settings.llm_model


def complete(system: str, user: str) -> str:
    settings = get_settings()
    if settings.llm_provider == "mock":
        return mock_llm.complete(system, user)
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"} if settings.llm_api_key else {}
    body = {
        "model": settings.llm_model, "temperature": 0, "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    try:
        with httpx.Client(timeout=settings.llm_timeout_seconds, transport=transport) as http:
            response = http.post(f"{settings.llm_base_url.rstrip('/')}/chat/completions", headers=headers, json=body)
    except httpx.TimeoutException:
        raise LLMError("the AI service took too long") from None
    except httpx.HTTPError:
        raise LLMError("the AI service cannot be reached") from None
    if response.status_code == 429:
        raise LLMError("the AI service is rate limited")
    if response.status_code != 200:
        raise LLMError(f"the AI service answered with status {response.status_code}")
    try:
        content = response.json()["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        content = None
    if not isinstance(content, str):
        raise LLMError("the AI service sent an unexpected answer")
    return content
