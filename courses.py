"""Three 30-day English courses: fixed syllabus, AI written lessons and exams, cached for reuse."""
from __future__ import annotations

import json
import random
import re

from ai import AIError, GroqAI
from memory import Memory
import texts

LEVELS = ("Beginner (A1-A2)", "Intermediate (B1-B2)", "Advanced (C1)")
PASS_PERCENT = 70

SYLLABUS = (
    """The alphabet, sounds and spelling|Greetings and introductions|Pronouns|Verb to be: am, is, are|
    Articles: a, an, the|Singular and plural nouns|This, that, these, those|Numbers, time and dates|
    Family words and possessives|Weekly review 1|Have and has|Present simple|Present simple questions and negatives|
    Daily routine vocabulary|Adjectives|Prepositions of place|There is and there are|Can and cannot|
    Food and shopping|Weekly review 2|Present continuous|Imperatives and requests|Question words|
    Prepositions of time|Past of be: was and were|Past simple regular verbs|Past simple irregular verbs|
    Future with will and going to|Writing a short paragraph about yourself|Final review""",
    """Tense review|Present perfect|Present perfect versus past simple|Past continuous|Past perfect|
    Future forms|Modals: should, must, might|Countable and uncountable nouns|Comparatives and superlatives|
    Weekly review 1|Gerunds and infinitives|First conditional|Second conditional|Passive voice: present and past|
    Relative clauses|Reported speech statements|Reported questions and requests|Phrasal verbs in daily life|
    Linking words|Weekly review 2|Subject-verb agreement|Question tags|Common prepositions with verbs and adjectives|
    Paragraph writing|Informal letters and email|Formal letters and applications|Telephone and meeting English|
    Reading comprehension skills|Describing graphs and pictures|Final review""",
    """Advanced use of tenses|Mixed conditionals|Inversion for emphasis|Cleft sentences|Advanced passive and causative|
    Subjunctive and unreal past|Modals of speculation and regret|Participle clauses|Noun clauses|Weekly review 1|
    Collocations|Idioms in context|Advanced phrasal verbs|Word formation|Nuance, register and tone|
    Hedging and polite disagreement|Discourse markers|Punctuation and sentence variety|Common advanced errors|
    Weekly review 2|Essay structure and thesis statements|Argumentative essays|Report writing|Summarising and paraphrasing|
    Critical reading|Presentation and public speaking|Debate and discussion|Job interview English|
    Translation between Bengali and English|Final review""",
)
TOPICS = [[t.strip() for t in level.replace("\n", "").split("|")] for level in SYLLABUS]


def unlocked(progress: dict, level: int, locking: bool) -> bool:
    return not locking or level == 0 or bool(progress["passed"][level - 1])


def explain_language() -> str:
    return "English" if texts.LANG.get() == "en" else "Bengali (keep all English examples in English)"


async def lesson(ai: GroqAI, memory: Memory, level: int, day: int) -> str:
    key = f"lesson:{level}:{day}:{texts.LANG.get()}"
    if cached := memory.cache_get(key):
        return cached
    topic = TOPICS[level][day - 1]
    text, cut = await ai.chat([
        {"role": "system", "content": "You are an expert English teacher writing one lesson of a 30-day "
         "course in simple Markdown. No tables. Be accurate; do not invent rules."},
        {"role": "user", "content":
            f"Level: {LEVELS[level]}. Day {day} of 30. Topic: {topic}.\nExplain in {explain_language()}.\n"
            "Include: '# Day title', goal, clear explanation with rules, 6 examples, 8 vocabulary words with "
            "meanings, a short dialogue, 5 practice exercises, then an answer key. About 600 words."},
    ], max_tokens=3500, temperature=0.4)
    if not cut:  # never cache a half written lesson
        memory.cache_set(key, text)
    return text


def parse_quiz(raw: str) -> list[dict]:
    """Keep only well formed questions."""
    match = re.search(r"\{.*\}", raw, flags=re.S)
    try:
        items = json.loads(match[0])["questions"] if match else []
    except (ValueError, KeyError, TypeError):
        return []
    good = []
    for item in items if isinstance(items, list) else []:
        try:
            options = [str(o).strip() for o in item["options"]]
            answer = item["answer"]
            question = str(item["question"]).strip()
        except (KeyError, TypeError):
            continue
        if question and len(options) == 4 and len(set(options)) == 4 and type(answer) is int and 0 <= answer < 4:
            good.append({"q": question, "options": options, "answer": answer})
    return good


async def make_quiz(ai: GroqAI, subject: str, count: int) -> list[dict]:
    prompt = (f"Write {count} multiple choice English-learning questions about: {subject}\n"
              f"Instructions to the learner are in {explain_language()}. Exactly one option is correct; check "
              "each one carefully. Vary which position is correct.\nReturn only JSON: "
              '{"questions":[{"question":"...","options":["a","b","c","d"],"answer":0}]}')
    for _ in range(2):
        raw, _cut = await ai.chat([{"role": "user", "content": prompt}], max_tokens=3000,
                                  temperature=0.4, json_mode=True)
        items = parse_quiz(raw)
        if len(items) >= max(count - 2, 1):
            return items[:count]
    raise AIError(texts.QUIZ_FAIL, "quiz JSON invalid twice")


async def exam(ai: GroqAI, memory: Memory, level: int, progress=None) -> list[dict]:
    key = f"exam:{level}:{texts.LANG.get()}"
    if cached := memory.cache_get(key):
        return json.loads(cached)
    items: list[dict] = []
    for part in range(3):
        part_key = f"{key}:{part}"  # saved per part, so a rate limit does not waste work
        if saved := memory.cache_get(part_key):
            items += json.loads(saved)
            continue
        if progress:
            await progress(f"{texts.QUIZ_MAKING} {part + 1}/3")
        topics = "; ".join(TOPICS[level][part * 10: part * 10 + 10])
        batch = await make_quiz(ai, f"level {LEVELS[level]}, one question on each of: {topics}", 10)
        memory.cache_set(part_key, json.dumps(batch, ensure_ascii=False))
        items += batch
    memory.cache_set(key, json.dumps(items, ensure_ascii=False))
    return items


def shuffled(items: list[dict]) -> list[dict]:
    out = []
    for item in random.sample(items, len(items)):
        order = random.sample(range(4), 4)
        out.append({"q": item["q"], "options": [item["options"][i] for i in order],
                    "answer": order.index(item["answer"])})
    return out
