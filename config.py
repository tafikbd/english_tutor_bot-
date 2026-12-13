"""All settings come from environment variables. No secrets live in code."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _str(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


def _int(name: str, default: int) -> int:
    raw = _str(name)
    try:
        return int(raw) if raw else default
    except ValueError:
        raise SystemExit(f"Environment variable {name} must be a whole number, got {raw!r}")


def _ids(name: str) -> frozenset[int]:
    raw = _str(name)
    try:
        return frozenset(int(x) for x in raw.replace(" ", "").split(",") if x)
    except ValueError:
        raise SystemExit(f"Environment variable {name} must be comma separated numeric Telegram IDs")


@dataclass(frozen=True)
class Config:
    telegram_token: str
    groq_api_key: str
    model: str
    fallback_model: str
    vision_model: str
    stt_model: str
    stt_language: str
    tts_model: str
    tts_voice: str
    reasoning_effort: str
    tpm: int
    max_output_tokens: int
    doc_max_tokens: int
    history_messages: int
    admin_ids: frozenset[int]
    allowed_ids: frozenset[int]
    admin_only: bool
    rate_per_minute: int
    max_file_mb: int
    max_pages: int
    ocr_max_pages: int
    summary_max_chunks: int
    data_dir: Path
    font_dir: Path
    bot_mode: str
    port: int
    external_url: str
    log_level: str
    course_lock: bool

    @property
    def request_token_limit(self) -> int:
        # Keep a safety margin under the tokens-per-minute limit of the account.
        return int(self.tpm * 0.9)


def load_config() -> Config:
    # BOT_TOKEN and TELEGRAM_TOKEN are accepted so an existing service keeps working.
    token = _str("TELEGRAM_BOT_TOKEN") or _str("BOT_TOKEN") or _str("TELEGRAM_TOKEN")
    key = _str("GROQ_API_KEY")
    missing = [n for n, v in (("TELEGRAM_BOT_TOKEN", token), ("GROQ_API_KEY", key)) if not v]
    if missing:
        raise SystemExit("Missing environment variables: " + ", ".join(missing))

    external = _str("WEBHOOK_URL") or _str("RENDER_EXTERNAL_URL")
    mode = _str("BOT_MODE", "auto").lower()
    if mode == "auto":
        mode = "webhook" if external else "polling"
    if mode not in {"polling", "webhook"}:
        raise SystemExit("BOT_MODE must be auto, polling or webhook")
    if mode == "webhook" and not external:
        raise SystemExit("BOT_MODE=webhook needs WEBHOOK_URL (or a Render web service)")

    return Config(
        telegram_token=token,
        groq_api_key=key,
        model=_str("GROQ_MODEL", "openai/gpt-oss-120b"),
        fallback_model=_str("GROQ_FALLBACK_MODEL", "openai/gpt-oss-20b"),
        vision_model=_str("GROQ_VISION_MODEL", "qwen/qwen3.8-27b"),
        stt_model=_str("GROQ_STT_MODEL", "whisper-large-v3"),
        stt_language=_str("STT_LANGUAGE"),
        tts_model=_str("GROQ_TTS_MODEL", "canopylabs/orpheus-v1-english"),
        tts_voice=_str("GROQ_TTS_VOICE", "troy"),
        reasoning_effort=_str("REASONING_EFFORT", "low"),
        tpm=_int("GROQ_TPM", 8000),
        max_output_tokens=_int("MAX_OUTPUT_TOKENS", 2500),
        doc_max_tokens=_int("DOC_MAX_TOKENS", 5000),
        history_messages=_int("HISTORY_MESSAGES", 12),
        admin_ids=_ids("ADMIN_IDS"),
        allowed_ids=_ids("ALLOWED_USER_IDS"),
        admin_only=_str("ADMIN_ONLY").lower() in {"1", "true", "yes"},
        rate_per_minute=_int("RATE_LIMIT_PER_MINUTE", 10),
        max_file_mb=min(_int("MAX_FILE_MB", 15), 20),  # Bot API download limit is 20 MB
        max_pages=_int("MAX_PDF_PAGES", 300),
        ocr_max_pages=_int("OCR_MAX_PAGES", 8),
        summary_max_chunks=_int("SUMMARY_MAX_CHUNKS", 12),
        data_dir=Path(_str("DATA_DIR") or BASE_DIR / "data"),
        font_dir=Path(_str("FONT_DIR") or BASE_DIR / "fonts"),
        bot_mode=mode,
        port=_int("PORT", 10000),
        external_url=external.rstrip("/"),
        log_level=_str("LOG_LEVEL", "INFO").upper(),
        course_lock=_str("COURSE_LOCK", "true").lower() not in {"0", "false", "no"},
    )
