"""Button menus: main menu, language, board questions, speaking, quiz and courses."""
from __future__ import annotations

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

import courses
import handlers
import progress as progress_store
import texts

SUBJECTS = ("English 1st Paper", "English 2nd Paper", "Bangla 1st Paper", "Bangla 2nd Paper", "ICT",
            "Arabic", "Al-Quran", "Al-Fiqh", "Islamic History")
BOARDS = ("Dhaka", "Rajshahi", "Cumilla", "Jashore", "Chattogram", "Barishal", "Sylhet", "Dinajpur",
          "Mymensingh", "Madrasah (Alim)", "Technical")
YEARS = tuple(str(y) for y in range(2026, 2018, -1))
STYLES = ("Questions only", "Short answers", "Detailed answers", "Exam-style model answers")
CHOICES = {"subject": SUBJECTS, "board": BOARDS, "year": YEARS, "style": STYLES}
FIELD_TEXT = {"subject": "B_SUBJECT", "board": "B_BOARDNAME", "year": "B_YEAR", "style": "B_STYLE"}
SPEAK = (("Daily life", "দৈনন্দিন জীবন"), ("Job interview", "চাকরির ইন্টারভিউ"), ("Shopping", "কেনাকাটা"),
         ("Classroom", "ক্লাসরুম"), ("Travel", "ভ্রমণ"), ("Free talk", "যেকোনো বিষয়"))


def button(label: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(label, callback_data=data, style="primary")  # blue, Bot API 9.4+


def grid(buttons: list, columns: int = 2, home: bool = True) -> InlineKeyboardMarkup:
    rows = [buttons[i:i + columns] for i in range(0, len(buttons), columns)]
    if home:
        rows.append([button(texts.B_HOME, "m:home")])
    return InlineKeyboardMarkup(rows)


async def show_language(message) -> None:
    await message.reply_text("🌐 আপনার ভাষা বেছে নিন\nChoose your language", reply_markup=InlineKeyboardMarkup(
        [[button("🇧🇩 বাংলা", "lang:bn"), button("🇬🇧 English", "lang:en")]]))


async def show_home(message) -> None:
    keys = [button(texts.get(name), "m:" + key) for name, key in (
        ("B_BOARD", "board"), ("B_SPEAK", "speak"), ("B_PDF", "pdf"), ("B_WORD", "docx"),
        ("B_VOICE", "voice"), ("B_FILE", "file"), ("B_QUIZ", "quiz"), ("B_SET", "settings"))]
    rows = [keys[i:i + 2] for i in range(0, len(keys), 2)] + [[button(texts.B_COURSE, "c:home")]]
    await message.reply_text(texts.START, reply_markup=InlineKeyboardMarkup(rows))


async def show_board(message, picked: dict) -> None:
    keys = []
    for field, label in FIELD_TEXT.items():
        chosen = f": {CHOICES[field][picked[field]]}" if field in picked else ""
        keys.append(button(texts.get(label) + chosen, f"b:pick:{field}"))
    if len(picked) == 4:
        keys.append(button(texts.B_MAKE, "b:go"))
    await message.reply_text(texts.BOARD, reply_markup=grid(keys))


async def show_courses(message, state: dict, locking: bool) -> None:
    data = state.get("progress") or progress_store.fresh()
    keys = []
    for level in range(3):
        lock = "" if courses.unlocked(data, level, locking) else "🔒 "
        keys.append(button(f"{lock}{texts.get(f'LEVEL{level}')} — {data['done'][level]}/30", f"c:lv:{level}"))
    await message.reply_text(texts.COURSE, reply_markup=grid(keys, 1))


async def show_level(message, data: dict, level: int) -> None:
    done = data["done"][level]
    keys = [button(f"{'✅' if day <= done else ('▶️' if day == done + 1 else '🔒')} {day}",
                   f"c:d:{level}:{day}") for day in range(1, 31)]
    rows = [keys[i:i + 5] for i in range(0, 30, 5)]
    if done < 30:
        rows.append([button(texts.B_TODAY.format(day=done + 1), f"c:d:{level}:{done + 1}")])
    rows.append([button(texts.B_EXAM, f"c:exam:{level}")])
    rows.append([button(texts.B_HOME, "m:home")])
    await message.reply_text(texts.LEVEL_PAGE.format(level=texts.get(f"LEVEL{level}"), done=done),
                             reply_markup=InlineKeyboardMarkup(rows))


# ---------------------------------------------------------------- quiz engine

async def ask_question(message, quiz: dict) -> None:
    item = quiz["items"][quiz["i"]]
    head = texts.QUIZ_Q.format(n=quiz["i"] + 1, total=len(quiz["items"]))
    body = "\n".join(f"{'ABCD'[n]}) {o}" for n, o in enumerate(item["options"]))
    keys = [button("ABCD"[n], f"q:{quiz['id']}:{quiz['i']}:{n}") for n in range(4)]
    await message.reply_text(f"{head}\n\n{item['q']}\n\n{body}"[:4096], reply_markup=grid(keys, 4, home=False))


async def start_quiz(message, memory, uid: int, items: list, level: int | None) -> None:
    number = memory.state(uid).get("quiz_no", 0) + 1
    quiz = {"id": number, "items": items, "i": 0, "score": 0, "level": level, "wrong": []}
    memory.update(uid, quiz=quiz, quiz_no=number, mode=None)
    await ask_question(message, quiz)


async def answer_quiz(context, message, uid: int, quiz_id: int, index: int, choice: int) -> None:
    s = handlers.svc(context)
    quiz = s.memory.state(uid).get("quiz")
    if not quiz or quiz["id"] != quiz_id or quiz["i"] != index:
        await message.reply_text(texts.QUIZ_OLD)
        return
    item = quiz["items"][index]
    right = choice == item["answer"]
    correct = f"{'ABCD'[item['answer']]}) {item['options'][item['answer']]}"
    exam_level = quiz["level"]
    quiz["score"] += right
    if not right:
        quiz["wrong"].append(f"{item['q']}\n→ {correct}")
    quiz["i"] += 1
    if exam_level is None:  # practice quiz gives feedback at once, an exam does not
        await message.reply_text(texts.RIGHT if right else texts.WRONG.format(answer=correct))
    if quiz["i"] < len(quiz["items"]):
        s.memory.update(uid, quiz=quiz)
        await ask_question(message, quiz)
        return
    s.memory.update(uid, quiz=None)
    score, total = quiz["score"], len(quiz["items"])
    if exam_level is None:
        await message.reply_text(texts.QUIZ_DONE.format(score=score, total=total), reply_markup=grid([]))
        return
    need = -(-total * courses.PASS_PERCENT // 100)
    if score < need:
        await message.reply_text(texts.EXAM_FAIL.format(score=score, total=total, need=need),
                                 reply_markup=grid([button(texts.B_EXAM, f"c:exam:{exam_level}")], 1))
        return
    data = s.memory.state(uid).get("progress") or progress_store.fresh()
    data["passed"][exam_level] = 1
    s.memory.update(uid, progress=data)
    await progress_store.save(context.bot, s.memory, s.cfg.telegram_token, uid)
    await message.reply_text(texts.EXAM_PASS.format(score=score, total=total))
    if quiz["wrong"]:
        await handlers.send(message, texts.REVIEW + "\n\n" + "\n\n".join(quiz["wrong"]))
    await show_courses(message, s.memory.state(uid), s.cfg.course_lock)


# ---------------------------------------------------------------- button presses

async def on_button(update, context) -> None:
    s, message, uid = handlers.svc(context), update.effective_message, update.effective_user.id
    parts = update.callback_query.data.split(":")
    area = parts[0]
    state = s.memory.state(uid)
    data = state.get("progress") or progress_store.fresh()

    def limited() -> int:  # only buttons that call the AI are throttled
        return s.access.throttle(uid)

    if area == "lang" and parts[1] in ("bn", "en"):
        s.memory.update(uid, lang=parts[1], mode=None)
        texts.LANG.set(parts[1])
        await progress_store.save(context.bot, s.memory, s.cfg.telegram_token, uid)
        await show_home(message)

    elif area == "m":
        s.memory.update(uid, mode=None)
        key = parts[1]
        if key == "home":
            await show_home(message)
        elif key == "board":
            await show_board(message, state.get("board", {}))
        elif key == "speak":
            await message.reply_text(texts.SPEAK_TOPICS, reply_markup=grid(
                [button(t[texts.LANG.get() == "bn"], f"sp:{i}") for i, t in enumerate(SPEAK)]))
        elif key in ("pdf", "docx"):
            s.memory.update(uid, mode="make_" + key)
            await message.reply_text(texts.GEN_ASK.format(fmt=key.upper()), reply_markup=grid([]))
        elif key == "voice":
            await message.reply_text(texts.VOICE_INFO, reply_markup=grid([button(texts.B_VOICE_T, "s:voice")], 1))
        elif key == "file":
            await message.reply_text(texts.FILE_INFO, reply_markup=grid([]))
        elif key == "quiz":
            s.memory.update(uid, mode="quiz_topic")
            await message.reply_text(texts.QUIZ_ASK, reply_markup=grid([]))
        elif key == "settings":
            await message.reply_text(texts.SETTINGS, reply_markup=grid(
                [button(texts.B_LANG, "s:lang"), button(texts.B_VOICE_T, "s:voice"),
                 button(texts.B_NEW, "s:new"), button(texts.B_STATUS, "s:status")]))

    elif area == "s":
        if parts[1] == "lang":
            await show_language(message)
        elif parts[1] == "voice":
            on = not state.get("voice")
            s.memory.update(uid, voice=on)
            await message.reply_text(texts.VOICE_ON if on else texts.VOICE_OFF)
        elif parts[1] == "new":
            s.memory.reset(uid)
            await message.reply_text(texts.NEW_CHAT)
        elif parts[1] == "status":
            await handlers.send_status(update, context)

    elif area == "b":
        picked = state.get("board", {})
        if parts[1] == "pick":
            field = parts[2]
            await message.reply_text(texts.CHOOSE, reply_markup=grid(
                [button(v, f"b:set:{field}:{i}") for i, v in enumerate(CHOICES[field])]))
        elif parts[1] == "set":
            picked[parts[2]] = int(parts[3])
            s.memory.update(uid, board=picked)
            await show_board(message, picked)
        elif parts[1] == "go" and len(picked) == 4:
            if wait := limited():
                await message.reply_text(texts.THROTTLED.format(sec=wait))
                return
            chosen = {f: CHOICES[f][i] for f, i in picked.items()}
            request = (f"Create a model question set for {chosen['subject']}, following the usual "
                       f"Bangladesh {chosen['board']} board exam pattern, {chosen['year']} syllabus. "
                       f"Include: {chosen['style']}. These are new model questions; do not claim they "
                       "appeared in any real exam. Keep it to about 700 words.")
            async with handlers.busy(message):
                answer = await s.assistant.one_off(request)
            s.assistant.remember(uid, request, answer)
            await handlers.send(message, answer)
            await message.reply_text(texts.BOARD_NOTE, reply_markup=grid([button(texts.B_AS_PDF, "x:pdf")], 1))

    elif area == "x":
        if state.get("last_answer"):
            await handlers.export(update, context, "pdf", state["last_answer"])

    elif area == "sp":
        topic = SPEAK[int(parts[1])]
        s.memory.update(uid, mode="speak", speak_topic=topic[0], doc_on=False)
        await message.reply_text(texts.SPEAK_START.format(topic=topic[texts.LANG.get() == "bn"]))

    elif area == "q":
        await answer_quiz(context, message, uid, int(parts[1]), int(parts[2]), int(parts[3]))

    elif area == "c":
        await course_button(context, message, uid, data, parts, limited)


async def course_button(context, message, uid: int, data: dict, parts: list, limited) -> None:
    s = handlers.svc(context)
    action = parts[1]
    if action == "home":
        await show_courses(message, s.memory.state(uid), s.cfg.course_lock)
        return
    level = int(parts[2])
    if not courses.unlocked(data, level, s.cfg.course_lock):
        await message.reply_text(texts.LOCKED)
        return
    if action == "lv":
        await show_level(message, data, level)
    elif action == "exam":
        if data["done"][level] < 30:
            await message.reply_text(texts.EXAM_LOCKED)
            return
        if wait := limited():
            await message.reply_text(texts.THROTTLED.format(sec=wait))
            return
        status = handlers.Status(message)
        await status(texts.QUIZ_MAKING)
        async with handlers.busy(message):
            items = await courses.exam(s.ai, s.memory, level, status)
        await status.done()
        await start_quiz(message, s.memory, uid, courses.shuffled(items), level)
    else:  # d = open a lesson, done = mark finished, pdf = download it
        day = int(parts[3])
        if not 1 <= day <= data["done"][level] + 1 or day > 30:
            await message.reply_text(texts.DAY_LOCKED)
            return
        if action == "done":
            if day == data["done"][level] + 1:
                data["done"][level] = day
                s.memory.update(uid, progress=data)
                await progress_store.save(context.bot, s.memory, s.cfg.telegram_token, uid)
                await message.reply_text(texts.DONE_OK.format(day=day))
            await show_level(message, data, level)
            return
        if wait := limited():
            await message.reply_text(texts.THROTTLED.format(sec=wait))
            return
        status = handlers.Status(message)
        await status(texts.LESSON_MAKING.format(day=day))
        async with handlers.busy(message):
            text = await courses.lesson(s.ai, s.memory, level, day)
        await status.done()
        if action == "pdf":
            class Press:  # export() only needs these two attributes
                effective_message = message
                effective_user = type("U", (), {"id": uid})
            await handlers.export(Press, context, "pdf", text)
            return
        await handlers.send(message, text)
        await message.reply_text(f"📚 {day}/30", reply_markup=grid(
            [button(texts.B_DONE, f"c:done:{level}:{day}"), button(texts.B_AS_PDF, f"c:pdf:{level}:{day}")], 1))
