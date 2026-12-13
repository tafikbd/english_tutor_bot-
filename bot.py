import os
import io
import logging
import tempfile
from pathlib import Path

from groq import Groq
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    ContextTypes, filters
)
from pypdf import PdfReader
from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm
from reportlab.lib import colors
from xml.sax.saxutils import escape

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
log = logging.getLogger(__name__)

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GROQ_API_KEY = os.environ["GROQ_API_KEY"]
MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
client = Groq(api_key=GROQ_API_KEY)

# Optional: set this environment variable to a comma-separated list
# of Telegram numeric user IDs to restrict the bot to your own account.
ALLOWED_USERS = {
    int(x.strip()) for x in os.environ.get("ALLOWED_USERS", "").split(",")
    if x.strip().isdigit()
}

SYSTEM_PROMPT = """
You are Sir English AI, a helpful general-purpose assistant.
Answer in the language used by the user, especially Bengali or English.
You can explain any subject, help with English learning, translate,
summarize, analyze documents, create study notes, and draft reports.
Be accurate. Do not invent facts. If information is uncertain, say so.
Use clear headings and examples when useful.
"""

def is_allowed(update: Update) -> bool:
    if not ALLOWED_USERS:
        return True
    user = update.effective_user
    return bool(user and user.id in ALLOWED_USERS)

async def reject_if_not_allowed(update: Update) -> bool:
    if not is_allowed(update):
        if update.message:
            await update.message.reply_text("এই বটটি ব্যবহারের অনুমতি তোমার নেই।")
        return True
    return False

def groq_chat(messages, max_tokens=3500):
    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0.4,
        max_tokens=max_tokens
    )
    return response.choices[0].message.content or ""

def split_message(text, limit=3900):
    chunks = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = limit
        chunks.append(text[:cut])
        text = text[cut:].lstrip()
    if text:
        chunks.append(text)
    return chunks

async def send_long(update: Update, text: str):
    for part in split_message(text):
        await update.message.reply_text(part)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await reject_if_not_allowed(update):
        return
    await update.message.reply_text(
        "আসসালামু আলাইকুম! আমি Sir English AI.\n\n"
        "এখন আমি সাধারণ AI Assistant হিসেবেও কাজ করতে পারি।\n"
        "যেকোনো প্রশ্ন লিখে পাঠাও।\n\n"
        "কমান্ড:\n"
        "/start — শুরু\n"
        "/help — সাহায্য\n"
        "/new — নতুন কথোপকথন\n"
        "/pdf বিষয় — ওই বিষয়ে PDF তৈরি\n"
        "/docx বিষয় — Word ফাইল তৈরি\n"
        "/txt বিষয় — TXT ফাইল তৈরি\n\n"
        "PDF/DOCX/TXT ফাইল পাঠালে আমি সেটি বিশ্লেষণ করার চেষ্টা করব।"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await reject_if_not_allowed(update):
        return
    await update.message.reply_text(
        "আমাকে যেকোনো প্রশ্ন করতে পারো।\n"
        "ফাইল বিশ্লেষণ: PDF, DOCX, TXT পাঠাও।\n"
        "ফাইল তৈরি: /pdf বিষয়, /docx বিষয়, /txt বিষয়\n"
        "নতুন চ্যাট: /new\n\n"
        "দীর্ঘ ডকুমেন্ট একাধিক অংশে বিশ্লেষণ করা হতে পারে।"
    )

async def new_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await reject_if_not_allowed(update):
        return
    context.user_data["history"] = []
    await update.message.reply_text("নতুন কথোপকথন শুরু হয়েছে। কী জানতে চাও?")

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await reject_if_not_allowed(update):
        return
    prompt = (update.message.text or "").strip()
    if not prompt:
        return

    await update.message.chat.send_action("typing")
    history = context.user_data.setdefault("history", [])
    history.append({"role": "user", "content": prompt})
    # Keep a bounded conversation history to avoid oversized API requests.
    history[:] = history[-12:]

    try:
        answer = groq_chat(
            [{"role": "system", "content": SYSTEM_PROMPT}] + history
        )
        history.append({"role": "assistant", "content": answer})
        history[:] = history[-12:]
        await send_long(update, answer)
    except Exception:
        log.exception("Groq chat failed")
        await update.message.reply_text(
            "দুঃখিত, AI উত্তর দিতে পারেনি। Groq API Key, model এবং API usage limit পরীক্ষা করো।"
        )

def read_document(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".pdf":
        reader = PdfReader(str(path))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    if ext == ".docx":
        doc = Document(str(path))
        return "\n".join(p.text for p in doc.paragraphs)
    if ext in {".txt", ".md"}:
        return path.read_text(encoding="utf-8", errors="replace")
    raise ValueError("শুধু PDF, DOCX, TXT বা MD ফাইল সমর্থিত।")

async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await reject_if_not_allowed(update):
        return
    message = update.message
    doc = message.document
    filename = (doc.file_name or "uploaded_file").replace("/", "_").replace("\\", "_")
    ext = Path(filename).suffix.lower()

    if ext not in {".pdf", ".docx", ".txt", ".md"}:
        await message.reply_text("এই ফাইলটি সমর্থিত নয়। PDF, DOCX, TXT বা MD পাঠাও।")
        return
    if doc.file_size and doc.file_size > 18 * 1024 * 1024:
        await message.reply_text("ফাইলটি ১৮ MB-এর বেশি। ছোট ফাইল পাঠাও।")
        return

    status = await message.reply_text("ফাইলটি পড়ছি ও বিশ্লেষণ করছি...")
    temp_path = None
    try:
        tg_file = await context.bot.get_file(doc.file_id)
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
            temp_path = Path(tmp.name)
        await tg_file.download_to_drive(custom_path=str(temp_path))
        extracted = read_document(temp_path)
        if not extracted.strip():
            await status.edit_text(
                "ফাইল থেকে পড়ার মতো টেক্সট পাওয়া যায়নি। এটি স্ক্যান করা PDF হলে OCR প্রয়োজন।"
            )
            return

        # Chunking helps large files; summarize each chunk before final synthesis.
        text = extracted[:70000]
        chunks = [text[i:i+18000] for i in range(0, len(text), 18000)]
        summaries = []
        for index, chunk in enumerate(chunks, 1):
            summary = groq_chat([
                {"role": "system", "content": "তুমি ডকুমেন্ট বিশ্লেষক। দেওয়া অংশের গুরুত্বপূর্ণ তথ্য, সংজ্ঞা, যুক্তি ও বিষয়বস্তু সংক্ষেপে বাংলায় তুলে ধরো। কোনো তথ্য বানাবে না।"},
                {"role": "user", "content": f"ফাইলের অংশ {index}/{len(chunks)}:\n{chunk}"}
            ], max_tokens=1800)
            summaries.append(summary)

        final = groq_chat([
            {"role": "system", "content": "তুমি সম্পূর্ণ ডকুমেন্ট বিশ্লেষক। অংশগুলোর সারাংশ একত্র করে নির্ভুল, সুসংগঠিত উত্তর দাও।"},
            {"role": "user", "content":
                "নিচের অংশভিত্তিক সারাংশ থেকে সম্পূর্ণ ফাইল বিশ্লেষণ করো। "
                "মূল বিষয়, বিস্তারিত সারাংশ, গুরুত্বপূর্ণ তথ্য, কঠিন শব্দ/ধারণা, "
                "এবং প্রয়োজনীয় প্রশ্নোত্তর দাও:\n\n" + "\n\n".join(summaries)}
        ], max_tokens=3500)

        await status.delete()
        await send_long(update, f"📄 ফাইল বিশ্লেষণ: {filename}\n\n{final}")
    except Exception as e:
        log.exception("File analysis failed")
        await status.edit_text(f"ফাইল বিশ্লেষণ করা যায়নি: {e}")
    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)

def build_pdf(text: str, path: Path):
    styles = getSampleStyleSheet()
    font_name = "Helvetica"
    font_path = Path("fonts/NotoSansBengali.ttf")
    if font_path.exists():
        if "NotoBengali" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("NotoBengali", str(font_path)))
        font_name = "NotoBengali"

    style = ParagraphStyle(
        "BodyBn", parent=styles["BodyText"], fontName=font_name,
        fontSize=10, leading=16, textColor=colors.black, spaceAfter=5
    )
    story = []
    for line in text.splitlines():
        story.append(Paragraph(escape(line) if line else " ", style))
        story.append(Spacer(1, 2*mm))
    pdf = SimpleDocTemplate(
        str(path), pagesize=A4,
        rightMargin=18*mm, leftMargin=18*mm,
        topMargin=18*mm, bottomMargin=18*mm
    )
    pdf.build(story)

async def create_file(update: Update, context: ContextTypes.DEFAULT_TYPE, fmt: str):
    if await reject_if_not_allowed(update):
        return
    topic = " ".join(context.args).strip()
    if not topic:
        await update.message.reply_text(
            f"ব্যবহার: /{fmt} যে বিষয়ে ফাইল তৈরি করতে চাও"
        )
        return

    status = await update.message.reply_text("বিষয়টি প্রস্তুত করছি...")
    temp_path = None
    try:
        content = groq_chat([
            {"role": "system", "content": "তুমি একজন দক্ষ লেখক ও শিক্ষাসহায়ক। ব্যবহারকারীর ভাষায় একটি সম্পূর্ণ, সুসংগঠিত, তথ্যভিত্তিক ডকুমেন্ট তৈরি করো। শিরোনাম, উপশিরোনাম ও প্রয়োজনমতো উদাহরণ দাও। বানানো তথ্য বা ভুয়া সূত্র দেবে না।"},
            {"role": "user", "content": f"এই বিষয়ে একটি ভালো ডকুমেন্ট তৈরি করো: {topic}"}
        ], max_tokens=5000)

        with tempfile.NamedTemporaryFile(delete=False, suffix=f".{fmt}") as tmp:
            temp_path = Path(tmp.name)

        if fmt == "pdf":
            build_pdf(content, temp_path)
        elif fmt == "docx":
            doc = Document()
            for line in content.splitlines():
                doc.add_paragraph(line)
            doc.save(str(temp_path))
        else:
            temp_path.write_text(content, encoding="utf-8")

        await status.delete()
        with open(temp_path, "rb") as f:
            await update.message.reply_document(
                document=f, filename=f"sir_english_ai_document.{fmt}",
                caption=f"তোমার {fmt.upper()} ফাইল তৈরি হয়েছে।"
            )
    except Exception:
        log.exception("Document generation failed")
        await status.edit_text(
            "ফাইল তৈরি করা যায়নি। Groq API Key, model এবং Render logs পরীক্ষা করো।"
        )
    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)

async def pdf_command(update, context):
    await create_file(update, context, "pdf")

async def docx_command(update, context):
    await create_file(update, context, "docx")

async def txt_command(update, context):
    await create_file(update, context, "txt")

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    log.exception("Unhandled bot error", exc_info=context.error)

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("new", new_chat))
    app.add_handler(CommandHandler("pdf", pdf_command))
    app.add_handler(CommandHandler("docx", docx_command))
    app.add_handler(CommandHandler("txt", txt_command))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_error_handler(error_handler)
    log.info("Sir English AI bot is starting...")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
