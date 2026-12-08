import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ChatAction
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
from sir_english.config import BOT_TOKEN
from sir_english.db import init_db, touch_user, clear_history, get_stats, record_quiz
from sir_english.ai import ask_ai
from sir_english.keyboards import main_menu, back_menu
from sir_english.quiz import make_question

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("sir-english")
MODES = {}
NAMES = {"teacher":"AI Teacher", "translate":"Translation", "grammar":"Grammar Master",
         "vocabulary":"Vocabulary", "writing":"Writing Assistant", "conversation":"Conversation"}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    touch_user(u.id, u.first_name)
    MODES[u.id] = "teacher"
    await update.message.reply_text(
        "🌟 Welcome to SIR ENGLISH AI!\n\nআমি তোমার personal AI English teacher। বাংলা বা English—যেকোনো ভাষায় লিখতে পারো।\n\nনিচের মেনু থেকে একটি mode বেছে নাও অথবা সরাসরি প্রশ্ন পাঠাও।",
        reply_markup=main_menu())

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("/start – Main menu\n/help – Help\n/progress – Learning stats\n/reset – Clear AI memory", reply_markup=main_menu())

async def show_progress(message, user_id, edit=False):
    s = get_stats(user_id)
    accuracy = (s["correct"] / s["quizzes"] * 100) if s["quizzes"] else 0
    text = f"📊 Your Progress\n\nAI messages: {s['messages']}\nQuiz answers: {s['quizzes']}\nCorrect: {s['correct']}\nAccuracy: {accuracy:.0f}%"
    if edit:
        await message.edit_text(text, reply_markup=back_menu())
    else:
        await message.reply_text(text, reply_markup=main_menu())

async def progress_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await show_progress(update.message, update.effective_user.id)

async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id
    touch_user(uid, q.from_user.first_name)
    data = q.data
    if data == "home":
        MODES[uid] = "teacher"
        await q.edit_message_text("🏠 Main Menu\nএকটি বিষয় বেছে নাও অথবা প্রশ্ন পাঠাও।", reply_markup=main_menu())
    elif data.startswith("mode:"):
        mode = data.split(":", 1)[1]
        MODES[uid] = mode
        await q.edit_message_text(f"✅ {NAMES.get(mode, 'AI Teacher')} mode চালু।\n\nএখন তোমার প্রশ্ন বা অনুশীলন পাঠাও।", reply_markup=back_menu())
    elif data == "clear":
        clear_history(uid)
        await q.edit_message_text("🧹 Conversation memory মুছে ফেলা হয়েছে।", reply_markup=main_menu())
    elif data == "progress":
        await show_progress(q.message, uid, edit=True)
    elif data == "quiz":
        item = make_question()
        context.user_data["quiz"] = item
        buttons = [[InlineKeyboardButton(f"{i+1}. {v}", callback_data=f"answer:{i}")] for i,v in enumerate(item[1])]
        buttons.append([InlineKeyboardButton("⬅️ Main Menu", callback_data="home")])
        await q.edit_message_text("🧠 Quick Quiz\n\n" + item[0], reply_markup=InlineKeyboardMarkup(buttons))
    elif data.startswith("answer:"):
        item = context.user_data.get("quiz")
        if not item:
            await q.edit_message_text("নতুন Quiz শুরু করো।", reply_markup=main_menu())
            return
        selected = int(data.split(":")[1])
        ok = selected == item[2]
        record_quiz(uid, ok)
        result = "✅ Correct!" if ok else f"❌ Correct answer: {item[1][item[2]]}"
        await q.edit_message_text(f"{result}\n\n📘 {item[3]}", reply_markup=main_menu())

async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    touch_user(u.id, u.first_name)
    text = update.message.text.strip()
    if not text:
        return
    status = await update.message.reply_text("⏳ উত্তর তৈরি করছি...")
    try:
        await update.effective_chat.send_action(ChatAction.TYPING)
        answer = await ask_ai(u.id, text, MODES.get(u.id, "teacher"))
        chunks = [answer[i:i+4000] for i in range(0, len(answer), 4000)]
        await status.edit_text(chunks[0])
        for chunk in chunks[1:]:
            await update.message.reply_text(chunk)
    except Exception:
        log.exception("AI request failed")
        await status.edit_text("⚠️ AI service-এ সমস্যা হয়েছে। API key, model এবং internet connection পরীক্ষা করে আবার চেষ্টা করো।")

async def reset_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    clear_history(update.effective_user.id)
    await update.message.reply_text("Conversation memory reset করা হয়েছে।", reply_markup=main_menu())

async def post_init(app):
    await app.bot.set_my_commands([("start","Open Sir English AI"),("help","How to use the bot"),("progress","View learning stats"),("reset","Clear AI memory")])

def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("progress", progress_cmd))
    app.add_handler(CommandHandler("reset", reset_cmd))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    log.info("SIR ENGLISH AI starting...")
    app.run_polling()

if __name__ == "__main__":
    main()
