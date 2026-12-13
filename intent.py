"""Small, predictable natural language routing (no extra AI call needed)."""
from __future__ import annotations

import re

_FORMATS = (
    ("docx", r"\bdocx\b|\bword (file|document|doc)\b|\b(ms|microsoft) word\b|ওয়ার্ড|ওয়ার্ড"),
    ("pdf", r"\bpdf\b|পিডিএফ"),
    ("txt", r"\btxt\b|\btext file\b|টেক্সট ফাইল"),
)
_MAKE = (
    r"\b(create|make|generate|prepare|write|build|convert|export|give me|send me|banao|banaw|bana|"
    r"toiri|tairi|dao|den|din)\b|বানাও|বানান|বানিয়ে|বানিয়ে|তৈরি|তৈরী|দাও|দিন|দেন|লিখে|করে দ"
)
_QUESTION = (
    r"^\s*(what|why|how|when|who|which|is|are|does|do)\b|"
    r"কী$|কি$|কেন$|কীভাবে|কিভাবে|কাকে বলে"
)
_SOURCE = (  # the file is mentioned as the source, not requested as output
    r"\b(this|my|uploaded) (pdf|docx|txt)\b|\b(from|in|read|summari[sz]e) (the )?(pdf|docx|txt)\b|"
    r"(এই|ওই|আপলোড করা) (পিডিএফ|pdf|docx)(টা|টি)?|(পিডিএফ|pdf|docx)(টা|টি)?[- ]?(থেকে|এর|তে)(?!\w)"
)
_PREVIOUS = (
    r"\b(this|that|above|previous|last) (answer|reply|response|text|message)\b|"
    r"^\s*(convert|export|save|send)?\s*(it|this|that)\b|আগের (উত্তর|লেখা)|উপরের|ওপরের|এই উত্তর|এটাকে|এটা"
)
_WHOLE = (
    r"summar|overview|key points|important (points|information)|main points|extract|study notes|"
    r"\bnotes\b|questions?\b.*\b(make|create|generate)|(make|create|generate)\b.*\b(questions?|mcq)|"
    r"\bmcq\b|vocabulary|analy[sz]e|সারসংক্ষেপ|সারাংশ|সামারি|মূল (কথা|বিষয়)|গুরুত্বপূর্ণ|নোট|"
    r"প্রশ্ন(ব্যাংক| তৈরি| বানা| করো| কর)|বিশ্লেষণ|শব্দার্থ|সম্পূর্ণ|পুরো"
)


def document_request(text: str) -> str | None:
    """Return 'pdf', 'docx' or 'txt' when the user asks for a file to be produced."""
    low = text.lower().strip().rstrip("?।.!")
    if not re.search(_MAKE, low):
        return None
    if re.search(_QUESTION, low):
        return None
    target = re.sub(_SOURCE, " ", low)
    for fmt, pattern in _FORMATS:
        if re.search(pattern, target):
            return fmt
    return None


def refers_to_previous(text: str) -> bool:
    return len(text) < 90 and bool(re.search(_PREVIOUS, text.lower()))


def wants_whole_document(text: str) -> bool:
    return bool(re.search(_WHOLE, text.lower()))


def has_bengali(text: str) -> bool:
    return bool(re.search(r"[ঀ-৿]", text))
