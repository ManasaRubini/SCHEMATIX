import json
import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def get_llm_status() -> dict[str, Any]:
    """Report truthfully whether an external LLM provider is explicitly allowed and configured."""
    provider = (settings.LLM_PROVIDER or "none").strip().lower()
    has_key = bool(settings.LLM_API_KEY and settings.LLM_API_KEY.strip())
    external_allowed = bool(settings.ALLOW_EXTERNAL_AI)
    active = provider not in ("", "none") and has_key and external_allowed
    return {
        "provider": provider if active else "none",
        "model": settings.LLM_MODEL if active else "deterministic-grounded",
        "external_ai_enabled": active,
        "privacy_mode": (
            "external_approved"
            if active
            else "local_only (no source code leaves your server)"
        ),
    }


def call_configured_llm(system_prompt: str, user_prompt: str) -> tuple[str | None, str | None]:
    """Call an OpenAI-compatible chat completions API ONLY when explicitly approved & configured.

    Returns (response_text, error_message). Never leaks API keys.
    """
    status = get_llm_status()
    if not status["external_ai_enabled"]:
        return None, None

    endpoint = "https://api.openai.com/v1/chat/completions"
    model = settings.LLM_MODEL or "gpt-4o-mini"

    try:
        with httpx.Client(timeout=25.0) as client:
            resp = client.post(
                endpoint,
                headers={
                    "Authorization": f"Bearer {settings.LLM_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "temperature": 0.1,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            return text, None
    except Exception as exc:
        logger.warning("Configured LLM provider unavailable (%s); falling back to grounded synthesis.", type(exc).__name__)
        return None, f"External LLM unavailable ({type(exc).__name__}); used grounded deterministic synthesis instead."


def try_parse_json_object(raw_text: str | None) -> dict[str, Any] | None:
    if not raw_text:
        return None
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None
