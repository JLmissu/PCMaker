"""Shared Gemini model routing with automatic 503 failover and cooldown."""
from threading import Lock
import time

import httpx
from google.genai import errors as genai_errors

from app import config

_COOLDOWN_LOCK = Lock()
_COOLDOWN_UNTIL: dict[str, float] = {}


def is_transient_model_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None)
    if code in {408, 429, 500, 502, 503, 504}:
        return True
    if isinstance(exc, (genai_errors.ServerError, TimeoutError, httpx.TimeoutException, httpx.NetworkError)):
        return True
    if "timeout" in type(exc).__name__.lower():
        return True
    return False


def mark_model_unavailable(model: str, exc: Exception) -> None:
    if not model or not is_transient_model_error(exc):
        return
    cooldown = int(getattr(config, "GEMINI_503_COOLDOWN_SECONDS", 120) or 0)
    if cooldown <= 0:
        return
    with _COOLDOWN_LOCK:
        _COOLDOWN_UNTIL[model] = time.monotonic() + cooldown


def mark_model_healthy(model: str) -> None:
    if not model:
        return
    with _COOLDOWN_LOCK:
        _COOLDOWN_UNTIL.pop(model, None)


def clear_model_cooldowns() -> None:
    with _COOLDOWN_LOCK:
        _COOLDOWN_UNTIL.clear()


def _dedupe(models: list[str]) -> list[str]:
    seen = set()
    ordered = []
    for m in models:
        m_clean = (m or "").strip()
        if m_clean and m_clean not in seen:
            seen.add(m_clean)
            ordered.append(m_clean)
    return ordered


def get_model_chain(role: str = "default") -> list[str]:
    """Return ordered model list for a role ('search' or 'reply'), deprioritizing models in 503 cooldown."""
    current_default = list(getattr(config, "GEMINI_MODELS", []) or [])
    initial_default = list(getattr(config, "_INITIAL_GEMINI_MODELS", current_default) or [])

    if current_default != initial_default:
        raw_models = current_default
    elif role == "search":
        raw_models = list(getattr(config, "GEMINI_PART_SEARCH_MODELS", []) or current_default)
    elif role == "reply":
        raw_models = list(getattr(config, "GEMINI_REPLY_MODELS", []) or current_default)
    else:
        raw_models = current_default

    models = _dedupe(raw_models)
    if len(models) <= 1:
        return models

    now = time.monotonic()
    ready = []
    cooling = []
    with _COOLDOWN_LOCK:
        for m in models:
            until = _COOLDOWN_UNTIL.get(m, 0.0)
            if until > now:
                cooling.append((until, m))
            else:
                _COOLDOWN_UNTIL.pop(m, None)
                ready.append(m)
    cooling.sort(key=lambda pair: pair[0])
    return ready + [m for _, m in cooling]
