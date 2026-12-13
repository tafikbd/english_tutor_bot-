"""Everything that talks to Groq: chat, vision OCR, speech to text, text to speech."""
from __future__ import annotations

import asyncio
import base64
import io
import logging
import random
import re
import time
import wave
from collections import deque

import groq
from groq import AsyncGroq

import texts
from config import Config

log = logging.getLogger("ai")
MAX_WAIT = 45  # seconds: the longest server requested pause we will sit through


class AIError(Exception):
    """Carries a Bengali message for the user; details go to the log."""

    def __init__(self, user_message: str, detail: str = ""):
        super().__init__(detail or user_message)
        self.user_message = user_message


def estimate_tokens(text: str) -> int:
    """Rough, deliberately cautious estimate. Bengali costs far more than English."""
    ascii_chars = sum(1 for c in text if ord(c) < 128)
    return int(ascii_chars / 3.6 + (len(text) - ascii_chars) * 0.8) + 4


class TokenWindow:
    """Spaces out requests so one minute stays under the account's token limit."""

    def __init__(self, tpm: int):
        self.tpm = tpm
        self.used: deque[tuple[float, int]] = deque()
        self.lock = asyncio.Lock()

    async def reserve(self, tokens: int) -> None:
        tokens = min(tokens, self.tpm)
        while True:
            async with self.lock:
                now = time.monotonic()
                while self.used and now - self.used[0][0] >= 60:
                    self.used.popleft()
                if sum(t for _, t in self.used) + tokens <= self.tpm:
                    self.used.append((now, tokens))
                    return
                wait = 60 - (now - self.used[0][0])
            await asyncio.sleep(min(max(wait, 0.5), 5))


def _retry_after(exc: Exception) -> float | None:
    try:
        return float(exc.response.headers.get("retry-after"))
    except (AttributeError, TypeError, ValueError):
        return None


def _model_problem(exc: Exception) -> bool:
    text = str(exc).lower()
    return any(s in text for s in ("model_not_found", "model_decommissioned", "decommissioned", "does not exist"))


def translate_error(exc: Exception) -> AIError:
    detail = f"{type(exc).__name__}: {exc}"
    if isinstance(exc, groq.AuthenticationError):
        return AIError(texts.GROQ_AUTH, detail)
    if isinstance(exc, groq.PermissionDeniedError):
        return AIError(texts.GROQ_PERMISSION, detail)
    if isinstance(exc, groq.NotFoundError) or (isinstance(exc, groq.BadRequestError) and _model_problem(exc)):
        return AIError(texts.GROQ_MODEL, detail)
    if isinstance(exc, groq.RateLimitError):
        sec = _retry_after(exc)
        if sec is None:
            wait = texts.WAIT_SOME
        elif sec < 120:
            wait = texts.SECONDS.format(n=int(sec))
        else:
            wait = texts.MINUTES.format(n=int(sec // 60))
        return AIError(texts.GROQ_RATE.format(wait=wait), detail)
    if isinstance(exc, groq.APIStatusError) and exc.status_code == 413:
        return AIError(texts.GROQ_TOO_LARGE, detail)
    if isinstance(exc, groq.APITimeoutError):  # must come before APIConnectionError
        return AIError(texts.GROQ_TIMEOUT, detail)
    if isinstance(exc, groq.APIConnectionError):
        return AIError(texts.GROQ_NETWORK, detail)
    return AIError(texts.GROQ_OTHER, detail)


class GroqAI:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        # Retries are handled here so that we control backoff and fallback.
        self.client = AsyncGroq(api_key=cfg.groq_api_key, timeout=90.0, max_retries=0)
        self.window = TokenWindow(cfg.tpm)
        self.slots = asyncio.Semaphore(4)

    async def close(self) -> None:
        await self.client.close()

    async def _retry(self, call, attempts: int = 4):
        for attempt in range(attempts):
            try:
                async with self.slots:
                    return await call()
            except (groq.RateLimitError, groq.APIConnectionError, groq.InternalServerError) as exc:
                wait = _retry_after(exc)
                if attempt == attempts - 1 or (wait is not None and wait > MAX_WAIT):
                    raise
                wait = wait if wait is not None else 2**attempt + random.random()
                log.warning("Groq %s, retrying in %.1fs", type(exc).__name__, wait)
                await asyncio.sleep(wait)

    def _reasoning_args(self, model: str) -> dict:
        # Parameters differ between model families, so GROQ_MODEL can be swapped freely.
        if "gpt-oss" in model:
            return {"reasoning_effort": self.cfg.reasoning_effort, "include_reasoning": False}
        if "qwen" in model:
            return {"reasoning_effort": "none"}
        return {}

    async def chat(self, messages: list[dict], max_tokens: int | None = None,
                   temperature: float = 0.5,
                   json_mode: bool = False) -> tuple[str, bool]:
        """Return (answer, was_cut_off)."""
        input_tokens = sum(estimate_tokens(m["content"]) for m in messages)
        room = self.cfg.request_token_limit - input_tokens
        if room < 300:
            raise AIError(texts.GROQ_TOO_LARGE, f"input of ~{input_tokens} tokens")
        max_tokens = min(max_tokens or self.cfg.max_output_tokens, room)

        models = [self.cfg.model]
        if self.cfg.fallback_model and self.cfg.fallback_model != self.cfg.model:
            models.append(self.cfg.fallback_model)

        for index, model in enumerate(models):
            await self.window.reserve(input_tokens + max_tokens)
            try:
                response = await self._retry(lambda: self.client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=temperature,
                    max_completion_tokens=max_tokens,
                    **({"response_format": {"type": "json_object"}} if json_mode else {}),
                    **self._reasoning_args(model),
                ))
            except (groq.RateLimitError, groq.NotFoundError, groq.BadRequestError) as exc:
                usable_fallback = not isinstance(exc, groq.BadRequestError) or _model_problem(exc)
                if index + 1 < len(models) and usable_fallback:
                    log.warning("Model %s failed (%s); using fallback", model, exc)
                    continue
                raise translate_error(exc) from exc
            except groq.APIError as exc:
                raise translate_error(exc) from exc
            choice = response.choices[0]
            answer = (choice.message.content or "").strip()
            answer = re.sub(r"<think>.*?</think>", "", answer, flags=re.S).strip()
            if not answer:
                raise AIError(texts.EMPTY_ANSWER, f"empty answer, finish={choice.finish_reason}")
            return answer, choice.finish_reason == "length"
        raise AIError(texts.GROQ_OTHER, "no model available")

    async def ocr(self, jpeg: bytes, instruction: str = "") -> str:
        prompt = instruction or (
            "Transcribe all text visible in this image exactly, in its original language and "
            "reading order. Write [unclear] where you cannot read. Do not add, translate or "
            "guess anything. If there is no text, reply with NO_TEXT."
        )
        url = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()
        content = [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": url}}]
        await self.window.reserve(3500)
        try:
            response = await self._retry(lambda: self.client.chat.completions.create(
                model=self.cfg.vision_model,
                messages=[{"role": "user", "content": content}],
                temperature=0,
                max_completion_tokens=2500,
                **self._reasoning_args(self.cfg.vision_model),
            ))
        except groq.APIError as exc:
            raise translate_error(exc) from exc
        answer = (response.choices[0].message.content or "").strip()
        return "" if answer == "NO_TEXT" else answer

    async def transcribe(self, filename: str, data: bytes) -> str:
        extra = {"language": self.cfg.stt_language} if self.cfg.stt_language else {}
        try:
            result = await self._retry(lambda: self.client.audio.transcriptions.create(
                file=(filename, data), model=self.cfg.stt_model, temperature=0,
                response_format="json", **extra,
            ))
        except groq.APIError as exc:
            raise translate_error(exc) from exc
        return (result.text or "").strip()

    async def speak(self, text: str) -> bytes:
        """English only. Orpheus accepts 200 characters per request, so join WAV parts."""
        parts = split_for_tts(text)
        frames, params = [], None
        try:
            for part in parts:
                response = await self._retry(lambda: self.client.audio.speech.create(
                    model=self.cfg.tts_model, voice=self.cfg.tts_voice,
                    input=part, response_format="wav",
                ))
                raw = await response.read()
                with wave.open(io.BytesIO(raw)) as wav:
                    params = params or wav.getparams()
                    frames.append(wav.readframes(wav.getnframes()))
        except (groq.APIError, wave.Error, EOFError) as exc:
            raise AIError(texts.TTS_FAIL, f"{type(exc).__name__}: {exc}") from exc
        out = io.BytesIO()
        with wave.open(out, "wb") as wav:
            wav.setnchannels(params.nchannels)
            wav.setsampwidth(params.sampwidth)
            wav.setframerate(params.framerate)
            wav.writeframes(b"".join(frames))
        return out.getvalue()


def split_for_tts(text: str, limit: int = 200, max_parts: int = 6) -> list[str]:
    words = re.sub(r"\s+", " ", re.sub(r"[*_`#>]", "", text)).strip().split(" ")
    parts, current = [], ""
    for word in words:
        word = word[:limit]
        if current and len(current) + 1 + len(word) > limit:
            parts.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        parts.append(current)
    return parts[:max_parts]
