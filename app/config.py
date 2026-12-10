"""Application configuration and environment validation for Brew Buddy."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_KB_PATH = PROJECT_ROOT / "kb" / "daily_brew_kb.json"

SUPPORTED_PROVIDERS = ("gemini", "groq")
DEFAULT_MODELS: dict[str, str] = {
    "gemini": "gemini-3.5-flash-lite",
    "groq": "openai/gpt-oss-20b",
}

_PLACEHOLDER_KEYS = {
    "",
    "your_gemini_api_key_here",
    "your_actual_gemini_api_key",
    "your_groq_api_key_here",
    "your_actual_groq_api_key",
    "replace_me",
    "changeme",
    "none",
    "null",
}

ProviderName = Literal["gemini", "groq"]


class ConfigurationError(ValueError):
    """Raised when required application or LLM configuration is missing or invalid."""


class MissingAPIKeyError(ConfigurationError):
    """Raised when the configured LLM provider API key is missing or still a placeholder."""


@dataclass(frozen=True)
class Settings:
    """Validated runtime settings for Brew Buddy."""

    provider: ProviderName
    api_key: str
    model: str
    temperature: float = 0.2
    max_output_tokens: int = 1200
    timeout_seconds: float = 30.0
    kb_path: Path = DEFAULT_KB_PATH

    def masked_api_key(self) -> str:
        """Return a redacted representation of the API key safe for logs and UI."""
        if len(self.api_key) <= 8:
            return "***"
        return f"{self.api_key[:4]}...{self.api_key[-4:]}"

    def __repr__(self) -> str:
        return (
            "Settings("
            f"provider={self.provider!r}, "
            f"api_key={self.masked_api_key()!r}, "
            f"model={self.model!r}, "
            f"temperature={self.temperature!r}, "
            f"max_output_tokens={self.max_output_tokens!r}, "
            f"timeout_seconds={self.timeout_seconds!r}, "
            f"kb_path={str(self.kb_path)!r}"
            ")"
        )


def _parse_float(raw: str, name: str, *, minimum: float, maximum: float) -> float:
    try:
        value = float(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be a valid number, got {raw!r}.") from exc
    if not (minimum <= value <= maximum):
        raise ConfigurationError(
            f"{name} must be between {minimum} and {maximum}, got {value}."
        )
    return value


def _parse_positive_int(raw: str, name: str) -> int:
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be a positive integer, got {raw!r}.") from exc
    if value <= 0:
        raise ConfigurationError(f"{name} must be greater than 0, got {value}.")
    return value


def _resolve_kb_path(raw_path: str | None) -> Path:
    if not raw_path or not raw_path.strip():
        return DEFAULT_KB_PATH
    candidate = Path(raw_path.strip())
    if candidate.is_absolute():
        return candidate
    return (PROJECT_ROOT / candidate).resolve()


def _clean_env_value(raw: str | None) -> str:
    if not raw:
        return ""
    return raw.strip().strip('"').strip("'")


def load_settings(
    *,
    env_file: Path | str | None = None,
    load_env: bool = True,
) -> Settings:
    """Load and validate application settings from environment variables and optional .env.

    Args:
        env_file: Optional path to a .env file. Defaults to PROJECT_ROOT / ".env" when load_env is True.
        load_env: Whether to call python-dotenv's load_dotenv before reading os.environ.

    Returns:
        Validated Settings instance with secrets masked in repr().

    Raises:
        ConfigurationError: If provider or numeric parameters are invalid.
        MissingAPIKeyError: If the required provider API key is missing or a placeholder.
    """
    if load_env:
        dotenv_target = Path(env_file) if env_file is not None else PROJECT_ROOT / ".env"
        if dotenv_target.exists():
            load_dotenv(dotenv_path=dotenv_target, override=False)

    raw_provider_env = _clean_env_value(os.getenv("LLM_PROVIDER")).lower()
    gemini_key = _clean_env_value(os.getenv("GEMINI_API_KEY"))
    groq_key = _clean_env_value(os.getenv("GROQ_API_KEY"))

    if not raw_provider_env:
        # Auto-select groq if only GROQ_API_KEY is configured and GEMINI_API_KEY is unset.
        if (
            gemini_key.lower() in _PLACEHOLDER_KEYS
            and groq_key.lower() not in _PLACEHOLDER_KEYS
        ):
            raw_provider = "groq"
        else:
            raw_provider = "gemini"
    else:
        raw_provider = raw_provider_env

    if raw_provider not in SUPPORTED_PROVIDERS:
        raise ConfigurationError(
            f"Unsupported LLM_PROVIDER {raw_provider!r}. "
            f"Expected one of: {', '.join(SUPPORTED_PROVIDERS)}."
        )
    provider: ProviderName = raw_provider  # type: ignore[assignment]

    if provider == "gemini":
        api_key = gemini_key
        key_var = "GEMINI_API_KEY"
        model = _clean_env_value(os.getenv("GEMINI_MODEL")) or DEFAULT_MODELS["gemini"]
    else:
        api_key = groq_key
        key_var = "GROQ_API_KEY"
        model = _clean_env_value(os.getenv("GROQ_MODEL")) or DEFAULT_MODELS["groq"]

    if api_key.lower() in _PLACEHOLDER_KEYS:
        raise MissingAPIKeyError(
            f"{key_var} is not set or still contains a placeholder value. "
            "Copy .env.example to .env and configure a valid API key."
        )

    temperature = _parse_float(
        os.getenv("LLM_TEMPERATURE", "0.2"),
        "LLM_TEMPERATURE",
        minimum=0.0,
        maximum=2.0,
    )
    max_output_tokens = _parse_positive_int(
        os.getenv("LLM_MAX_OUTPUT_TOKENS", "1200"),
        "LLM_MAX_OUTPUT_TOKENS",
    )
    timeout_seconds = _parse_float(
        os.getenv("LLM_TIMEOUT_SECONDS", "30"),
        "LLM_TIMEOUT_SECONDS",
        minimum=1.0,
        maximum=300.0,
    )
    kb_path = _resolve_kb_path(os.getenv("KB_PATH"))

    return Settings(
        provider=provider,
        api_key=api_key,
        model=model,
        temperature=temperature,
        max_output_tokens=max_output_tokens,
        timeout_seconds=timeout_seconds,
        kb_path=kb_path,
    )
