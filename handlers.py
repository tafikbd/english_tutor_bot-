"""Telegram handlers."""
from __future__ import annotations

import asyncio
import html
import io
import logging
import re
import tempfile
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from functools import wraps
from pathlib import Path

from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.error import BadRequest, Conflict, NetworkError, TelegramError
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, ContextTypes,
                          MessageHandler, filters)

import courses
import documents
import files
import menu
import progress as progress_store
import texts
from ai import AIError
from intent import document_request, has_bengali, refers_to_previous

log = logging.getLogger("handlers")
_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
_heavy = asyncio.Semaphore(2)  # limits memory use on small servers
_last_alert = 0.0
STARTED = time.time()


def svc(context: ContextTypes.DEFAULT_TYPE):
    return context.application.bot_data["services"]


def guarded(func):
    """Access control, throttling, one job per user at a time, and friendly errors."""
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user, message = update.effective_user, update.effective_message
        if not user or not message:
            return
        s, query = svc(context), update.callback_query
        access = s.access
        if query:
            try:
                await query.answer()
            except TelegramError:
                pass
        texts.LANG.set(s.memory.state(user.id).get("lang", "bn"))
        if not access.allowed(user.id):
            await message.reply_text(texts.NOT_ALLOWED.format(uid=user.id))
            return
        if not query and (wait := access.throttle(user.id)):
            await message.reply_text(texts.THROTTLED.format(sec=wait))
            return
        lock = _locks[user.id]
        if lock.locked():
            await message.reply_text(texts.BUSY)
        async with lock:
            await progress_store.restore(context.bot, s.memory, s.cfg.telegram_token, user.id)
            texts.LANG.set(s.memory.state(user.id).get("lang", "bn"))
            try:
                await func(update, context)
            except AIError as exc:
                log.warning("AI error for user %s: %s", user.id, exc)
                await message.reply_text(exc.user_message)
                await alert_admins(context, f"AI error: {exc}")
            except files.FileError as exc:
                log.info("File rejected: %s", exc)
                await message.reply_text(texts.FILE_BROKEN)
            except NetworkError as exc:
                log.warning("Telegram network error: %s", exc)
                await message.reply_text(texts.TG_ERROR)
            except TelegramError:
                raise
            except Exception as exc:
                log.exception("Unhandled error")
                await message.reply_text(texts.UNKNOWN)
                await alert_admins(context, f"{type(exc).__name__}: {exc}")
    return wrapper


async def alert_admins(context: ContextTypes.DEFAULT_TYPE, detail: str) -> None:
    """At most one technical alert every five minutes."""
    global _last_alert
    if time.time() - _last_alert < 300:
        return
    _last_alert = time.time()
    for admin in svc(context).cfg.admin_ids:
        try:
            await context.bot.send_message(admin, f"🛠️ {detail[:1500]}")
        except TelegramError:
            pass


def to_html(text: str) -> str:
    """Convert the model's Markdown to the small HTML subset Telegram accepts."""
    out = []
    for index, part in enumerate(re.split(r"```[\w+-]*\n?(.*?)```", text, flags=re.S)):
        if index % 2:
            out.append(f"<pre>{html.escape(part)}</pre>")
            continue
        part = html.escape(part)
        part = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", part)
        part = re.sub(r"\*\*([^*\n<]+)\*\*", r"<b>\1</b>", part)
        part = re.sub(r"(?m)^#{1,4}\s+(.+)$",
                      lambda m: "<b>" + re.sub(r"</?b>", "", m[1]) + "</b>", part)
        out.append(part)
    return "".join(out)


def split_message(text: str, limit: int = 3500) -> list[str]:
    parts = []
    while len(text) > limit:
        cut = max(text.rfind("\n\n", 0, limit), text.rfind("\n", 0, limit))
        if cut < limit // 2:
            cut = text.rfind(" ", 0, limit)
        if cut < limit // 2:
            cut = limit
        head, text = text[:cut], text[cut:].lstrip("\n")
        if head.count("```") % 2:  # keep code blocks balanced across messages
            head, text = head + "\n```", "```\n" + text
        parts.append(head)
    return parts + [text]


async def send(message, text: str) -> None:
    for part in split_message(text):
        try:
            await message.reply_text(to_html(part), parse_mode=ParseMode.HTML)
        except BadRequest:
            await message.reply_text(part[:4096])


@asynccontextmanager
async def busy(message, action: str = ChatAction.TYPING):
    """Keep the 'typing…' indicator alive while working."""
    async def pulse():
        while True:
            try:
                await message.chat.send_action(action)
            except TelegramError:
                pass
            await asyncio.sleep(4.5)

    task = asyncio.create_task(pulse())
    try:
        yield
    finally:
        task.cancel()


class Status:
    """One editable progress message."""

    def __init__(self, message):
        self.source, self.note = message, None

    async def __call__(self, text: str) -> None:
        try:
            if self.note is None:
                self.note = await self.source.reply_text(text)
            else:
                await self.note.edit_text(text)
        except TelegramError:
            pass

    async def done(self) -> None:
        if self.note:
            try:
                await self.note.delete()
            except TelegramError:
                pass


# ---------------------------------------------------------------- core actions

async def export(update, context, fmt: str, markdown: str, warning: str = "") -> None:
    """Build a file from finished Markdown and send it."""
    message = update.effective_message
    title = documents.title_of(markdown, "Document")
    async with busy(message, ChatAction.UPLOAD_DOCUMENT):
        with tempfile.TemporaryDirectory() as folder:
            name = files.safe_name(title, "document")[:60]
            path = Path(folder) / f"{name}.{fmt}"
            try:
                await asyncio.to_thread(documents.MAKERS[fmt], markdown, path, title)
            except documents.FontError as exc:
                log.error("PDF font problem: %s", exc)
                await message.reply_text(texts.FONT_MISSING)
                path = path.with_suffix(".docx")
                await asyncio.to_thread(documents.make_docx, markdown, path, title)
            with path.open("rb") as handle:
                await message.reply_document(handle, filename=path.name, caption=title[:200],
                                             write_timeout=120, read_timeout=120)
    if warning:
        await message.reply_text(warning)


async def make_file(update: Update, context, fmt: str, request: str) -> None:
    s, message, uid = svc(context), update.effective_message, update.effective_user.id
    status = Status(message)
    await status(texts.GEN_WORKING.format(fmt=fmt.upper()))
    async with _heavy, busy(message, ChatAction.UPLOAD_DOCUMENT):
        previous = s.memory.state(uid).get("last_answer")
        if previous and refers_to_previous(request):
            markdown, warning = previous, ""
        else:
            markdown, warning = await s.assistant.write_document(uid, request, status)
        await export(update, context, fmt, markdown, warning)
    await status.done()
    s.assistant.remember(uid, request, markdown)


async def handle_text(update: Update, context, text: str, spoken: bool = False) -> None:
    s, message, uid = svc(context), update.effective_message, update.effective_user.id
    state = s.memory.state(uid)
    mode = state.get("mode") or ""
    if mode.startswith("make_"):
        s.memory.update(uid, mode=None)
        await make_file(update, context, mode[5:], text)
        return
    if mode == "quiz_topic":
        async with busy(message):
            items = await courses.make_quiz(s.ai, text[:300], 5)
        await menu.start_quiz(message, s.memory, uid, items, None)
        return
    if fmt := document_request(text):
        await make_file(update, context, fmt, text)
        return
    status = Status(message)
    async with busy(message):
        answer = await s.assistant.reply(uid, text, status)
    await status.done()
    await send(message, answer)
    state = s.memory.state(uid)
    speakable = answer.rsplit("💬", 1)[-1].strip() if state.get("mode") == "speak" else answer
    if (state.get("mode") == "speak" or (spoken and state.get("voice"))) and not has_bengali(speakable):
        try:
            await speak(update, context, speakable)
        except AIError as exc:  # the text answer is already sent
            log.warning("TTS failed: %s", exc)


async def speak(update: Update, context, text: str) -> None:
    async with busy(update.effective_message, ChatAction.UPLOAD_VOICE):
        audio = await svc(context).ai.speak(text)
    stream = io.BytesIO(audio)
    await update.effective_message.reply_audio(stream, filename="sir-english.wav", title="Sir English")


async def download(message, attachment, folder: str, name: str, max_mb: int) -> Path | None:
    if (attachment.file_size or 0) > max_mb * 1024 * 1024:
        await message.reply_text(texts.FILE_TOO_LARGE.format(mb=max_mb))
        return None
    path = Path(folder) / name  # name is always chosen by the bot or sanitised
    remote = await attachment.get_file(read_timeout=60)
    await remote.download_to_drive(path, read_timeout=120)
    return path


async def read_document(update: Update, context, file_id: str, name: str, ext: str,
                        force_ocr: bool = False) -> bool:
    """Download, extract (with OCR if needed) and activate a file for questions."""
    s, message, uid = svc(context), update.effective_message, update.effective_user.id
    status = Status(message)
    await status(texts.FILE_READING)
    async with _heavy, busy(message):
        with tempfile.TemporaryDirectory() as folder:
            remote = await context.bot.get_file(file_id, read_timeout=60)
            path = Path(folder) / f"upload{ext}"
            await remote.download_to_drive(path, read_timeout=120)
            result = await asyncio.to_thread(files.extract, path, ext, s.cfg.max_pages, force_ocr)
            text, notes = result.text, list(result.notes)
            if result.scanned_pages:
                pages = result.scanned_pages[: s.cfg.ocr_max_pages]
                ocr_text = []
                try:
                    for number, index in enumerate(pages, 1):
                        await status(f"🔍 OCR: {number}/{len(pages)}")
                        image = await asyncio.to_thread(files.render_pdf_page, path, index)
                        if found := await s.ai.ocr(image):
                            ocr_text.append(f"[Page {index + 1} - OCR]\n{found}")
                    notes.append(texts.NOTE_OCR.format(n=len(pages)))
                    if len(result.scanned_pages) > len(pages):
                        notes.append(texts.NOTE_SKIPPED.format(n=len(result.scanned_pages) - len(pages)))
                except AIError as exc:
                    if not text:
                        raise
                    log.warning("OCR stopped: %s", exc)
                    notes.append(texts.NOTE_OCR_FAIL)
                text = "\n\n".join(filter(None, [text, *ocr_text]))
    await status.done()
    if not text.strip():
        await message.reply_text(texts.FILE_EMPTY)
        return False
    s.memory.update(uid, doc=text, doc_name=name, doc_on=True, mode=None,
                    doc_file=file_id, doc_ext=ext, last_answer=None)
    extra = "".join(f"\n⚠️ {n}" for n in notes)
    await message.reply_text(texts.FILE_READY.format(name=name, chars=len(text), notes=extra))
    return True


async def process_audio(update: Update, context, attachment, filename: str, is_voice: bool) -> None:
    s, message, uid = svc(context), update.effective_message, update.effective_user.id
    await message.reply_text(texts.AUDIO_WORKING)
    async with _heavy, busy(message):
        with tempfile.TemporaryDirectory() as folder:
            path = await download(message, attachment, folder, filename, s.cfg.max_file_mb)
            if path is None:
                return
            data = await asyncio.to_thread(path.read_bytes)
        transcript = await s.ai.transcribe(filename, data)
    if not transcript:
        await message.reply_text(texts.AUDIO_EMPTY)
        return
    for part in split_message(texts.AUDIO_HEARD.format(text=transcript)):
        await message.reply_text(part)
    if is_voice:
        await handle_text(update, context, transcript, spoken=True)
        return
    s.memory.update(uid, doc=transcript, doc_name=filename, doc_on=True, doc_file=None, doc_ext=None)
    if message.caption:
        await handle_text(update, context, message.caption)


# ---------------------------------------------------------------- handlers

@guarded
async def start(update, context):
    s, uid = svc(context), update.effective_user.id
    s.memory.update(uid, mode=None)
    if s.memory.state(uid).get("lang"):
        await menu.show_home(update.effective_message)
    else:
        await menu.show_language(update.effective_message)


@guarded
async def language_command(update, context):
    await menu.show_language(update.effective_message)


@guarded
async def course_command(update, context):
    s = svc(context)
    await menu.show_courses(update.effective_message, s.memory.state(update.effective_user.id), s.cfg.course_lock)


@guarded
async def help_command(update, context):
    await update.effective_message.reply_text(texts.HELP)


@guarded
async def new_chat(update, context):
    svc(context).memory.reset(update.effective_user.id)
    await update.effective_message.reply_text(texts.NEW_CHAT)


@guarded
async def generate_command(update, context):
    message = update.effective_message
    fmt = message.text.split()[0].lstrip("/").split("@")[0].lower()
    request = message.text.partition(" ")[2].strip()
    if not request and message.reply_to_message and message.reply_to_message.text:
        request = "Turn this text into a well formatted document:\n" + message.reply_to_message.text
    if not request:
        await message.reply_text(texts.GEN_ASK.format(fmt=fmt))
        return
    await make_file(update, context, fmt, request)


@guarded
async def analyze(update, context):
    s, message, uid = svc(context), update.effective_message, update.effective_user.id
    argument = " ".join(context.args or []).strip()
    if argument.lower() == "off":
        s.memory.update(uid, doc_on=False)
        await message.reply_text(texts.DOC_OFF)
        return
    if not s.memory.state(uid).get("doc"):
        await message.reply_text(texts.NO_DOC)
        return
    s.memory.update(uid, doc_on=True)
    await handle_text(update, context,
                      argument or "Analyze this file: summary, key points and important information.")


@guarded
async def ocr_command(update, context):
    s, message, uid = svc(context), update.effective_message, update.effective_user.id
    state = s.memory.state(uid)
    if state.get("doc_ext") != ".pdf" or not state.get("doc_file"):
        await message.reply_text(texts.NO_DOC)
        return
    await read_document(update, context, state["doc_file"], state["doc_name"], ".pdf", force_ocr=True)


@guarded
async def say(update, context):
    message = update.effective_message
    text = message.text.partition(" ")[2].strip()
    if not text:
        await message.reply_text(texts.TTS_USAGE)
    elif has_bengali(text):
        await message.reply_text(texts.TTS_BENGALI)
    else:
        await speak(update, context, text)


@guarded
async def voice_toggle(update, context):
    on = bool(context.args) and context.args[0].lower() == "on"
    svc(context).memory.update(update.effective_user.id, voice=on)
    await update.effective_message.reply_text(texts.VOICE_ON if on else texts.VOICE_OFF)


async def send_status(update, context):
    s, uid = svc(context), update.effective_user.id
    state = s.memory.state(uid)
    await update.effective_message.reply_text(texts.STATUS.format(
        minutes=int((time.time() - STARTED) // 60), model=s.cfg.model, mode=s.cfg.bot_mode,
        count=len(s.memory.history(uid)),
        doc=state.get("doc_name") if state.get("doc_on") else texts.NONE))


@guarded
async def status_command(update, context):
    await send_status(update, context)


@guarded
async def admin(update, context):
    s, uid, message = svc(context), update.effective_user.id, update.effective_message
    if not s.access.is_admin(uid):
        await message.reply_text(texts.NOT_ALLOWED.format(uid=uid))
        return
    c = s.cfg
    await message.reply_text(
        "🛠️ Admin\n"
        f"Chat: {c.model}\nFallback: {c.fallback_model}\nVision/OCR: {c.vision_model}\n"
        f"STT: {c.stt_model}\nTTS: {c.tts_model} ({c.tts_voice})\n"
        f"TPM budget: {c.tpm}\nPDF: {documents.fonts_status()}\n"
        f"Users with history: {s.memory.user_count()}\n"
        f"Access: {'admin only' if c.admin_only else ('list' if c.allowed_ids else 'public')}\n"
        f"Mode: {c.bot_mode}")


@guarded
async def on_text(update, context):
    await handle_text(update, context, update.effective_message.text.strip())


@guarded
async def on_voice(update, context):
    voice = update.effective_message.voice
    await process_audio(update, context, voice, "voice.ogg", is_voice=True)


@guarded
async def on_audio(update, context):
    audio = update.effective_message.audio
    ext = Path(audio.file_name or "audio.mp3").suffix.lower()
    if ext not in files.AUDIO_EXT:
        await update.effective_message.reply_text(texts.FILE_BAD_TYPE)
        return
    ext = ".ogg" if ext in {".oga", ".opus"} else ext
    await process_audio(update, context, audio, f"audio{ext}", is_voice=False)


@guarded
async def on_photo(update, context):
    s, message, uid = svc(context), update.effective_message, update.effective_user.id
    attachment = message.photo[-1] if message.photo else message.document
    async with _heavy, busy(message):
        with tempfile.TemporaryDirectory() as folder:
            path = await download(message, attachment, folder, "image", s.cfg.max_file_mb)
            if path is None:
                return
            jpeg = await asyncio.to_thread(files.to_jpeg, path)
        caption = (message.caption or "").strip()
        found = await s.ai.ocr(jpeg)
        if not found:
            answer = await s.ai.ocr(jpeg, caption or "Describe this image briefly in Bengali.")
            await send(message, answer or texts.FILE_EMPTY)
            return
    s.memory.update(uid, doc=found, doc_name="image", doc_on=True, doc_file=None, doc_ext=None)
    if caption:
        await handle_text(update, context, caption)
    else:
        await send(message, found)


@guarded
async def on_document(update, context):
    message = update.effective_message
    document = message.document
    name = files.safe_name(document.file_name or "file")
    ext = Path(name).suffix.lower()
    max_mb = svc(context).cfg.max_file_mb
    if ext in files.AUDIO_EXT:
        ext = ".ogg" if ext in {".oga", ".opus"} else ext
        await process_audio(update, context, document, f"audio{ext}", is_voice=False)
        return
    if ext not in files.DOC_EXT:
        await message.reply_text(texts.FILE_BAD_TYPE)
        return
    if (document.file_size or 0) > max_mb * 1024 * 1024:
        await message.reply_text(texts.FILE_TOO_LARGE.format(mb=max_mb))
        return
    if await read_document(update, context, document.file_id, name, ext) and message.caption:
        await handle_text(update, context, message.caption)


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    error = context.error
    if isinstance(error, Conflict):
        log.error("CONFLICT: another program is polling with this bot token. Stop the other copy.")
        return
    if isinstance(error, NetworkError) and not isinstance(error, BadRequest):
        log.warning("Telegram network error: %s", error)
        return
    log.error("Telegram error", exc_info=error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(texts.TG_ERROR)
        except TelegramError:
            pass


def register(app: Application) -> None:
    private = filters.ChatType.PRIVATE & filters.UpdateType.MESSAGE
    for names, callback in (
        (["start", "menu"], start), ("language", language_command), ("course", course_command), ("help", help_command), ("new", new_chat),
        (["pdf", "docx", "txt"], generate_command), ("analyze", analyze), ("ocr", ocr_command),
        ("say", say), ("voice", voice_toggle), ("status", status_command), ("admin", admin),
    ):
        app.add_handler(CommandHandler(names, callback, filters=private))
    app.add_handler(CallbackQueryHandler(guarded(menu.on_button)))
    app.add_handler(MessageHandler(private & filters.VOICE, on_voice))
    app.add_handler(MessageHandler(private & filters.AUDIO, on_audio))
    app.add_handler(MessageHandler(private & (filters.PHOTO | filters.Document.IMAGE), on_photo))
    app.add_handler(MessageHandler(private & filters.Document.ALL, on_document))
    app.add_handler(MessageHandler(private & filters.TEXT & ~filters.COMMAND, on_text))
    app.add_error_handler(on_error)
