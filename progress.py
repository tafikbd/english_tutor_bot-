"""Keeps language and course progress safe on hosts with temporary disks.

A small signed code is stored in a pinned message in the user's own chat. If the database is
wiped by a restart, it is read back from there.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import re

from telegram.error import BadRequest, TelegramError

import texts
from memory import Memory

log = logging.getLogger("progress")


def fresh() -> dict:
    return {"done": [0, 0, 0], "passed": [0, 0, 0]}


def encode(secret: str, uid: int, lang: str, data: dict) -> str:
    body = f"SE1:{lang}:{'.'.join(map(str, data['done']))}:{'.'.join(map(str, data['passed']))}"
    sign = hmac.new(secret.encode(), f"{uid}:{body}".encode(), hashlib.sha256).hexdigest()[:16]
    return f"{body}:{sign}"


def decode(secret: str, uid: int, text: str) -> tuple[str, dict] | None:
    m = re.search(r"SE1:(bn|en):([\d.]+):([\d.]+):[0-9a-f]{16}", text or "")
    if not m:
        return None
    data = {"done": [int(x) for x in m[2].split(".")], "passed": [int(x) for x in m[3].split(".")]}
    if len(data["done"]) != 3 or len(data["passed"]) != 3:
        return None
    if not hmac.compare_digest(encode(secret, uid, m[1], data), m[0]):
        return None
    return m[1], data


async def restore(bot, memory: Memory, secret: str, uid: int) -> None:
    state = memory.state(uid)
    if state.get("synced") or state.get("lang"):
        return
    try:
        pinned = (await bot.get_chat(uid)).pinned_message
    except TelegramError as exc:
        log.warning("Could not check pinned progress: %s", exc)
        return
    changes = {"synced": True}
    author = getattr(pinned, "from_user", None) if pinned else None
    if author and author.id == bot.id and (found := decode(secret, uid, getattr(pinned, "text", ""))):
        changes.update(lang=found[0], progress=found[1], pin_id=pinned.message_id)
    memory.update(uid, **changes)


async def save(bot, memory: Memory, secret: str, uid: int) -> None:
    state = memory.state(uid)
    code = encode(secret, uid, state.get("lang", "bn"), state.get("progress") or fresh())
    text = f"{texts.PIN}\n\n{code}"
    try:
        if state.get("pin_id"):
            try:
                await bot.edit_message_text(text, chat_id=uid, message_id=state["pin_id"])
                return
            except BadRequest as exc:
                if "not modified" in str(exc).lower():
                    return
        message = await bot.send_message(uid, text, disable_notification=True)
        memory.update(uid, pin_id=message.message_id)
        await bot.pin_chat_message(uid, message.message_id, disable_notification=True)
    except TelegramError as exc:
        log.warning("Could not save pinned progress: %s", exc)
