"""Sir English AI: entry point.  Run with:  python bot.py"""
from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass

from telegram import BotCommand, Update
from telegram.ext import Application, ApplicationBuilder

import documents
import handlers
from access import Access
from ai import GroqAI
from assistant import Assistant
from config import Config, load_config
from memory import Memory


@dataclass
class Services:
    cfg: Config
    access: Access
    memory: Memory
    ai: GroqAI
    assistant: Assistant


class Redact(logging.Formatter):
    """Removes secrets from log lines, including tracebacks."""

    def __init__(self, secrets: list[str]):
        super().__init__("%(asctime)s %(levelname)s %(name)s: %(message)s")
        self.secrets = secrets

    def format(self, record):
        text = super().format(record)
        for secret in self.secrets:
            text = text.replace(secret, "***")
        return text


def setup_logging(cfg: Config) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(Redact([cfg.telegram_token, cfg.groq_api_key]))
    logging.basicConfig(level=cfg.log_level, handlers=[handler], force=True)
    for noisy in ("httpx", "httpcore", "tornado.access"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


async def post_init(app: Application) -> None:
    await app.bot.set_my_commands([BotCommand(c, d) for c, d in (
        ("menu", "মেনু / Menu"), ("course", "কোর্স / Course"), ("language", "ভাষা / Language"),
        ("help", "সাহায্য / Help"), ("new", "নতুন কথোপকথন"),
        ("pdf", "PDF তৈরি"), ("docx", "Word ফাইল তৈরি"), ("txt", "TXT ফাইল তৈরি"),
        ("analyze", "ফাইল বিশ্লেষণ"), ("status", "অবস্থা"),
    )])


async def post_shutdown(app: Application) -> None:
    services = app.bot_data["services"]
    await services.ai.close()
    services.memory.close()


def build(cfg: Config) -> Application:
    documents.register_fonts(cfg.font_dir)
    memory = Memory(cfg.data_dir, cfg.history_messages)
    ai = GroqAI(cfg)
    app = (
        ApplicationBuilder()
        .token(cfg.telegram_token)
        .concurrent_updates(32)
        .connect_timeout(20).read_timeout(30).write_timeout(60).pool_timeout(20)
        .connection_pool_size(64)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )
    app.bot_data["services"] = Services(cfg, Access(cfg), memory, ai, Assistant(cfg, ai, memory))
    handlers.register(app)
    return app


def main() -> None:
    cfg = load_config()
    setup_logging(cfg)
    log = logging.getLogger("bot")
    app = build(cfg)
    log.info("Starting in %s mode with model %s", cfg.bot_mode, cfg.model)
    if cfg.bot_mode == "webhook":
        digest = hashlib.sha256(cfg.telegram_token.encode()).hexdigest()
        path = f"tg-{digest[:24]}"
        app.run_webhook(
            listen="0.0.0.0",
            port=cfg.port,
            url_path=path,
            webhook_url=f"{cfg.external_url}/{path}",
            secret_token=digest[24:56],
            allowed_updates=[Update.MESSAGE, Update.CALLBACK_QUERY],
        )
    else:
        # run_polling removes any old webhook first; bootstrap_retries rides out restarts.
        app.run_polling(allowed_updates=[Update.MESSAGE, Update.CALLBACK_QUERY], bootstrap_retries=5)


if __name__ == "__main__":
    main()
