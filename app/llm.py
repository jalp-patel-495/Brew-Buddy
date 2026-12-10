"""LLM provider integration for Brew Buddy (Gemini and Groq)."""

from __future__ import annotations

import time
from dataclasses import replace
from typing import Any

from app.config import Settings, load_settings


class LLMAPIError(RuntimeError):
    """Sanitized provider error raised when an LLM API call fails."""


def _sanitize_provider_error(exc: Exception, provider: str, api_key: str) -> str:
    raw = str(exc) or exc.__class__.__name__
    if api_key:
        raw = raw.replace(api_key, "***")
    lower = raw.lower()

    if any(tok in lower for tok in ("api_key_invalid", "invalid api key", "unauthorized", "401", "403", "authentication")):
        return f"{provider.capitalize()} rejected the API key (invalid or unauthorized). Please check your key and try again."
    if any(tok in lower for tok in ("quota", "rate limit", "rate_limit", "429", "resource_exhausted")):
        return f"{provider.capitalize()} rate limit or quota exceeded (429). Please wait a moment or switch provider/key."
    if any(tok in lower for tok in ("503", "unavailable", "high demand", "overloaded")):
        return f"{provider.capitalize()} model is temporarily busy (503). Please retry in a few seconds or switch provider in the sidebar."
    if any(tok in lower for tok in ("timeout", "timed out", "deadline")):
        return f"{provider.capitalize()} API request timed out. Please check your network and retry."
    if any(tok in lower for tok in ("model_not_found", "not found", "404")):
        return f"Configured {provider.capitalize()} model was not found. Check GEMINI_MODEL / GROQ_MODEL in .env."
    return f"{provider.capitalize()} API request failed: {raw}"


def _extract_gemini_text(response: Any) -> str:
    """Extract all non-thought text parts from a Gemini response safely."""
    candidates = getattr(response, "candidates", None) or []
    if candidates:
        content = getattr(candidates[0], "content", None)
        parts = getattr(content, "parts", None) or []
        collected = [
            part.text
            for part in parts
            if getattr(part, "text", None) and not getattr(part, "thought", False)
        ]
        if collected:
            return "".join(collected).strip()
    return (getattr(response, "text", None) or "").strip()


def _call_gemini(
    system_prompt: str,
    user_prompt: str,
    settings: Settings,
) -> dict[str, Any]:
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise RuntimeError(
            "The 'google-genai' package is required for LLM_PROVIDER='gemini'. "
            "Install dependencies with: pip install -r requirements.txt"
        ) from exc

    http_options_cls = getattr(types, "HttpOptions", None)
    if http_options_cls is not None:
        client = genai.Client(
            api_key=settings.api_key,
            http_options=http_options_cls(timeout=int(settings.timeout_seconds * 1000)),
        )
    else:
        client = genai.Client(api_key=settings.api_key)

    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        temperature=settings.temperature,
        max_output_tokens=settings.max_output_tokens,
    )

    start = time.perf_counter()
    try:
        response = client.models.generate_content(
            model=settings.model,
            contents=user_prompt,
            config=config,
        )
    except Exception as exc:
        raise LLMAPIError(
            _sanitize_provider_error(exc, "gemini", settings.api_key)
        ) from exc
    latency = time.perf_counter() - start

    answer = _extract_gemini_text(response)
    if not answer:
        raise LLMAPIError("Gemini returned an empty response. Please try again.")

    usage = getattr(response, "usage_metadata", None)
    input_tokens = getattr(usage, "prompt_token_count", None) if usage else None
    output_tokens = getattr(usage, "candidates_token_count", None) if usage else None
    candidates = getattr(response, "candidates", None) or []
    finish_reason = getattr(candidates[0], "finish_reason", None) if candidates else None

    return {
        "answer": answer,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "latency": latency,
        "provider": settings.provider,
        "model": settings.model,
        "finish_reason": str(finish_reason) if finish_reason is not None else None,
    }


def _call_groq(
    system_prompt: str,
    user_prompt: str,
    settings: Settings,
) -> dict[str, Any]:
    try:
        from groq import Groq
    except ImportError as exc:
        raise RuntimeError(
            "The 'groq' package is required for LLM_PROVIDER='groq'. "
            "Install dependencies with: pip install -r requirements.txt"
        ) from exc

    client = Groq(api_key=settings.api_key, timeout=settings.timeout_seconds)

    start = time.perf_counter()
    try:
        response = client.chat.completions.create(
            model=settings.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=settings.temperature,
            max_tokens=settings.max_output_tokens,
        )
    except Exception as exc:
        raise LLMAPIError(
            _sanitize_provider_error(exc, "groq", settings.api_key)
        ) from exc
    latency = time.perf_counter() - start

    choices = getattr(response, "choices", None) or []
    first_message = choices[0].message if choices else None
    answer = (getattr(first_message, "content", None) or "").strip()
    if not answer:
        raise LLMAPIError("Groq returned an empty response. Please try again.")

    usage = getattr(response, "usage", None)
    input_tokens = getattr(usage, "prompt_tokens", None) if usage else None
    output_tokens = getattr(usage, "completion_tokens", None) if usage else None
    finish_reason = getattr(choices[0], "finish_reason", None) if choices else None

    return {
        "answer": answer,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "latency": latency,
        "provider": settings.provider,
        "model": settings.model,
        "finish_reason": finish_reason,
    }


def generate_response(
    system_prompt: str,
    user_prompt: str,
    *,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Execute a live LLM call and return text, actual token usage, and latency."""
    active_settings = settings if settings is not None else load_settings()

    if active_settings.provider == "gemini":
        return _call_gemini(system_prompt, user_prompt, active_settings)
    if active_settings.provider == "groq":
        return _call_groq(system_prompt, user_prompt, active_settings)

    raise ValueError(f"Unsupported provider: {active_settings.provider!r}")


def test_llm_connection(*, settings: Settings | None = None) -> dict[str, Any]:
    """Perform a minimal live API probe to verify credentials and connectivity."""
    active_settings = settings if settings is not None else load_settings()
    probe_settings = replace(active_settings, temperature=0.0, max_output_tokens=128)
    result = generate_response(
        "Reply with OK.",
        "Connection test: reply with OK.",
        settings=probe_settings,
    )
    return {
        "ok": True,
        "provider": result["provider"],
        "model": result["model"],
        "latency": round(float(result["latency"]), 4),
    }
