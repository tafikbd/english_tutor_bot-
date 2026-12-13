"""Every user facing message in Bengali and English.

`texts.NAME` returns the string in the language of the user being served (a context variable).
"""
from contextvars import ContextVar

LANG: ContextVar[str] = ContextVar("lang", default="bn")

# name: (Bengali, English)
_T = {
"START": ("👋 Sir English-এ আপনাকে স্বাগতম!\nআমি আপনার ইংরেজি শেখার সহকারী।\nনিচের অপশনগুলো থেকে বেছে নিন:",
          "👋 Welcome to Sir English!\nI am your English learning assistant.\nChoose an option below:"),
"HELP": (
"📚 যা যা করতে পারি\n\n/menu — প্রধান মেনু\n/course — ৩০ দিনের কোর্স\n/pdf বিষয় — PDF\n/docx বিষয় — Word\n"
"/txt বিষয় — TXT\n/analyze — ফাইল বিশ্লেষণ (/analyze off বন্ধ)\n/ocr — PDF আবার OCR\n/say English text — অডিও\n"
"/voice on|off — ভয়েস উত্তর\n/language — ভাষা বদল\n/new — নতুন কথোপকথন (কোর্সের অগ্রগতি থাকে)\n/status — অবস্থা\n\n"
"যেকোনো প্রশ্ন, ফাইল, ছবি বা ভয়েস সরাসরিও পাঠাতে পারেন।",
"📚 What I can do\n\n/menu — main menu\n/course — 30-day courses\n/pdf topic — PDF\n/docx topic — Word file\n"
"/txt topic — TXT file\n/analyze — analyze your file (/analyze off to stop)\n/ocr — re-read a PDF with OCR\n"
"/say English text — audio\n/voice on|off — voice replies\n/language — change language\n"
"/new — new conversation (course progress is kept)\n/status — status\n\nYou can also just send any question, file, photo or voice message."),
"NOT_ALLOWED": ("⛔ দুঃখিত, এই বট ব্যবহারের অনুমতি আপনার নেই। আপনার ID: {uid}", "⛔ Sorry, you are not allowed to use this bot. Your ID: {uid}"),
"THROTTLED": ("⏳ অনেক দ্রুত অনুরোধ আসছে। {sec} সেকেন্ড পরে আবার চেষ্টা করুন।", "⏳ Too many requests. Try again in {sec} seconds."),
"BUSY": ("⏳ আগের কাজটি শেষ হচ্ছে, তারপর এটি ধরছি।", "⏳ Finishing your previous request first."),
"NEW_CHAT": ("🧹 নতুন কথোপকথন শুরু হলো।", "🧹 New conversation started."),
"GROQ_AUTH": ("🔑 AI সার্ভিসের API key সঠিক নয়। অ্যাডমিনকে জানান।", "🔑 The AI service key is invalid. Please tell the admin."),
"GROQ_PERMISSION": ("🔒 এই মডেল ব্যবহারের অনুমতি নেই। অ্যাডমিনকে জানান।", "🔒 No permission for this AI model. Please tell the admin."),
"GROQ_MODEL": ("🧩 AI মডেলটি পাওয়া যাচ্ছে না। অ্যাডমিনকে মডেল বদলাতে হবে।", "🧩 The AI model is unavailable. The admin needs to change it."),
"GROQ_RATE": ("🚦 ব্যবহার-সীমা পূর্ণ হয়েছে। {wait} পরে আবার চেষ্টা করুন।", "🚦 Usage limit reached. Try again after {wait}."),
"GROQ_TOO_LARGE": ("📏 অনুরোধটি অনেক বড়। ভাগ করে পাঠান।", "📏 That request is too large. Please split it."),
"GROQ_NETWORK": ("🌐 AI সার্ভিসে সংযোগ হচ্ছে না। একটু পরে চেষ্টা করুন।", "🌐 Cannot reach the AI service. Try again shortly."),
"GROQ_TIMEOUT": ("⌛ AI বেশি সময় নিচ্ছে। আবার চেষ্টা করুন।", "⌛ The AI took too long. Please try again."),
"GROQ_OTHER": ("⚠️ AI সার্ভিসে সমস্যা হয়েছে। একটু পরে চেষ্টা করুন।", "⚠️ The AI service had a problem. Try again shortly."),
"EMPTY_ANSWER": ("⚠️ কোনো উত্তর পাওয়া যায়নি। অন্যভাবে লিখুন।", "⚠️ No answer was returned. Please rephrase."),
"WAIT_SOME": ("কিছুক্ষণ", "a while"), "SECONDS": ("{n} সেকেন্ড", "{n} seconds"), "MINUTES": ("{n} মিনিট", "{n} minutes"),
"TG_ERROR": ("📡 Telegram-এ সমস্যা হয়েছে। আবার চেষ্টা করুন।", "📡 Telegram had a problem. Please try again."),
"UNKNOWN": ("⚠️ অপ্রত্যাশিত সমস্যা হয়েছে।", "⚠️ Something unexpected went wrong."),
"FILE_TOO_LARGE": ("📦 ফাইলটি অনেক বড়। সর্বোচ্চ {mb} MB।", "📦 File too large. Maximum {mb} MB."),
"FILE_BAD_TYPE": ("❌ এই ফাইল সমর্থিত নয়। PDF, DOCX, TXT, MD, XLSX, CSV, ছবি বা অডিও পাঠান।", "❌ Unsupported file. Send PDF, DOCX, TXT, MD, XLSX, CSV, an image or audio."),
"FILE_BROKEN": ("❌ ফাইলটি পড়া যাচ্ছে না। নষ্ট বা পাসওয়ার্ড দেওয়া হতে পারে।", "❌ I cannot read this file. It may be damaged or password protected."),
"FILE_EMPTY": ("📭 ফাইলে পড়ার মতো লেখা পাওয়া যায়নি।", "📭 No readable text was found."),
"FILE_READING": ("📥 ফাইল পড়ছি…", "📥 Reading the file…"),
"FILE_READY": ("✅ \"{name}\" পড়া হয়েছে ({chars:,} অক্ষর)।{notes}\n\nএখন প্রশ্ন করুন, বা লিখুন \"সারসংক্ষেপ দাও\"।\nফাইল মোড বন্ধ করতে /analyze off",
               "✅ Read \"{name}\" ({chars:,} characters).{notes}\n\nAsk a question, or write \"give me a summary\".\nUse /analyze off to leave file mode."),
"NOTE_OCR": ("{n}টি পৃষ্ঠা OCR দিয়ে পড়া হয়েছে; ভুল থাকতে পারে", "{n} pages read with OCR; there may be mistakes"),
"NOTE_SKIPPED": ("{n}টি স্ক্যান পৃষ্ঠা বাদ গেছে (OCR সীমা)", "{n} scanned pages skipped (OCR limit)"),
"NOTE_OCR_FAIL": ("কিছু পৃষ্ঠার OCR করা যায়নি", "Some pages could not be read with OCR"),
"NOTE_PAGES": ("মোট {total} পৃষ্ঠার প্রথম {max}টি পড়া হয়েছে", "Read the first {max} of {total} pages"),
"NOTE_CHARS": ("প্রথম {n:,} অক্ষর রাখা হয়েছে", "Kept the first {n:,} characters"),
"NO_DOC": ("📄 আগে একটি ফাইল পাঠান।", "📄 Please send a file first."),
"DOC_OFF": ("📕 ফাইল মোড বন্ধ।", "📕 File mode is off."),
"PROGRESS": ("🔎 বড় ফাইল বিশ্লেষণ করছি: {done}/{total}…", "🔎 Analyzing a large file: {done}/{total}…"),
"PARTIAL": ("\n\n⚠️ শুধু প্রথম {done}টি অংশ (মোট {total}) বিশ্লেষণ করা হয়েছে।", "\n\n⚠️ Only the first {done} of {total} parts were analyzed."),
"CONTINUE": ("\n\n… (বাকিটা চাইলে \"চালিয়ে যাও\" লিখুন)", "\n\n… (write \"continue\" for the rest)"),
"GEN_ASK": ("✍️ কোন বিষয়ে {fmt} বানাবো? বিষয়টি লিখে পাঠান।", "✍️ What should the {fmt} be about? Send the topic."),
"GEN_WORKING": ("🛠️ {fmt} তৈরি করছি…", "🛠️ Creating the {fmt}…"),
"FONT_MISSING": ("🔤 বাংলা ফন্ট পাওয়া যায়নি, তাই Word ফাইল দিচ্ছি।", "🔤 Bengali font is missing, so here is a Word file instead."),
"GEN_TRUNCATED": ("⚠️ শেষ অংশ অসম্পূর্ণ থাকতে পারে।", "⚠️ The ending may be incomplete."),
"AUDIO_WORKING": ("🎧 অডিও শুনছি…", "🎧 Listening…"),
"AUDIO_EMPTY": ("🔇 কোনো কথা বোঝা যায়নি।", "🔇 I could not make out any speech."),
"AUDIO_HEARD": ("🗣️ শুনলাম:\n{text}", "🗣️ I heard:\n{text}"),
"TTS_BENGALI": ("🔈 বাংলা অডিও সমর্থিত নয়। ইংরেজি পাঠান।", "🔈 Bengali audio is not supported. Send English."),
"TTS_USAGE": ("ব্যবহার: /say Good morning!", "Usage: /say Good morning!"),
"TTS_FAIL": ("🔇 অডিও তৈরি করা গেল না। অ্যাডমিনকে Groq Console দেখতে বলুন।", "🔇 Could not create audio. Ask the admin to check the Groq Console."),
"VOICE_ON": ("🔊 ভয়েস উত্তর চালু (শুধু ইংরেজি)", "🔊 Voice replies on (English only)"),
"VOICE_OFF": ("🔇 ভয়েস উত্তর বন্ধ", "🔇 Voice replies off"),
"STATUS": ("✅ সচল ({minutes} মিনিট)\nমডেল: {model}\nমোড: {mode}\nইতিহাস: {count}\nসক্রিয় ফাইল: {doc}",
           "✅ Online ({minutes} min)\nModel: {model}\nMode: {mode}\nHistory: {count}\nActive file: {doc}"),
"NONE": ("নেই", "none"),
# menu
"B_BOARD": ("📘 বোর্ড প্রশ্ন", "📘 Board Question"), "B_SPEAK": ("🗣 ইংরেজি বলা", "🗣 English Speaking"),
"B_PDF": ("📕 PDF বানান", "📕 Make PDF"), "B_WORD": ("📄 Word বানান", "📄 Make Word"),
"B_VOICE": ("🎙 ভয়েস / বলুন", "🎙 Voice / Say"), "B_FILE": ("🔍 ফাইল বিশ্লেষণ", "🔍 File Analyze"),
"B_QUIZ": ("❓ কুইজ / MCQ", "❓ Quiz / MCQ"), "B_SET": ("⚙️ সেটিংস", "⚙️ Settings"),
"B_COURSE": ("🎓 ৩০ দিনের ইংরেজি কোর্স", "🎓 30-Day English Course"),
"B_HOME": ("⬅️ প্রধান মেনু", "⬅️ Main menu"),
"VOICE_INFO": ("🎙 ভয়েস মেসেজ পাঠান, আমি শুনে উত্তর দেব।\nইংরেজি উচ্চারণ শুনতে: /say Hello, how are you?",
               "🎙 Send a voice message and I will reply.\nTo hear English: /say Hello, how are you?"),
"FILE_INFO": ("🔍 PDF, DOCX, TXT, XLSX, CSV বা ছবি পাঠান। তারপর প্রশ্ন করুন।", "🔍 Send a PDF, DOCX, TXT, XLSX, CSV or photo, then ask about it."),
"SETTINGS": ("⚙️ সেটিংস", "⚙️ Settings"),
"B_LANG": ("🌐 Language / ভাষা", "🌐 Language / ভাষা"), "B_VOICE_T": ("🔊 ভয়েস চালু/বন্ধ", "🔊 Voice on/off"),
"B_NEW": ("🧹 নতুন কথোপকথন", "🧹 New chat"), "B_STATUS": ("ℹ️ অবস্থা", "ℹ️ Status"),
# board questions
"BOARD": ("📚 বোর্ড প্রশ্ন\nবিষয়, বোর্ড, বছর ও উত্তরের ধরন বেছে নিন:", "📚 Board Question\nChoose subject, board, year and answer style:"),
"B_SUBJECT": ("📖 বিষয়", "📖 Subject"), "B_BOARDNAME": ("🏛 বোর্ড", "🏛 Board"),
"B_YEAR": ("📅 বছর", "📅 Year"), "B_STYLE": ("✍️ উত্তরের ধরন", "✍️ Answer Style"),
"B_MAKE": ("✅ প্রশ্ন তৈরি করো", "✅ Create questions"), "CHOOSE": ("একটি বেছে নিন:", "Choose one:"),
"BOARD_NOTE": ("⚠️ এগুলো AI-তৈরি মডেল প্রশ্ন, আসল বোর্ড প্রশ্ন নয়। আসল প্রশ্নপত্রের PDF বা ছবি পাঠালে সেটি থেকে উত্তর দেব।",
               "⚠️ These are AI-made model questions, not real board papers. Send a real paper (PDF or photo) and I will answer from it."),
"B_AS_PDF": ("📄 PDF হিসেবে নিন", "📄 Get as PDF"),
# speaking and quiz
"SPEAK_TOPICS": ("🗣 কোন বিষয়ে ইংরেজি বলা অনুশীলন করবেন?", "🗣 What would you like to practise talking about?"),
"SPEAK_START": ("✅ অনুশীলন শুরু: {topic}\nইংরেজিতে লিখুন বা ভয়েস পাঠান। আমি ভুল ঠিক করে দেব। থামাতে /menu",
                "✅ Practice started: {topic}\nType or send voice in English. I will correct you. /menu to stop."),
"QUIZ_ASK": ("❓ কোন বিষয়ে কুইজ? বিষয়টি লিখে পাঠান (যেমন: Tense, Article)।", "❓ Quiz on which topic? Send it (e.g. Tense, Articles)."),
"QUIZ_MAKING": ("📝 প্রশ্ন তৈরি করছি…", "📝 Preparing questions…"),
"QUIZ_FAIL": ("⚠️ কুইজ তৈরি করা গেল না। আবার চেষ্টা করুন।", "⚠️ Could not build the quiz. Please try again."),
"QUIZ_Q": ("প্রশ্ন {n}/{total}", "Question {n}/{total}"),
"RIGHT": ("✅ সঠিক!", "✅ Correct!"), "WRONG": ("❌ ভুল। সঠিক উত্তর: {answer}", "❌ Wrong. Correct answer: {answer}"),
"QUIZ_DONE": ("🏁 শেষ! আপনার স্কোর {score}/{total}", "🏁 Finished! Your score: {score}/{total}"),
"QUIZ_OLD": ("এই প্রশ্নটি আর সক্রিয় নেই।", "This question is no longer active."),
# course
"COURSE": ("🎓 ৩০ দিনের ইংরেজি কোর্স\nপ্রতি লেভেল শেষে ৩০ প্রশ্নের পরীক্ষা। ৭০% পেলে পরের লেভেল খুলবে।",
           "🎓 30-Day English Course\nEach level ends with a 30-question exam. Score 70% to unlock the next one."),
"LEVEL0": ("🟢 Beginner (শুরু)", "🟢 Beginner"), "LEVEL1": ("🟡 Intermediate (মধ্যম)", "🟡 Intermediate"),
"LEVEL2": ("🔴 Advanced (উচ্চতর)", "🔴 Advanced"),
"LOCKED": ("🔒 আগে আগের লেভেলের পরীক্ষায় পাস করুন।", "🔒 Pass the previous level's exam first."),
"LEVEL_PAGE": ("{level}\nসম্পন্ন: {done}/30 দিন", "{level}\nCompleted: {done}/30 days"),
"B_TODAY": ("▶️ দিন {day} শুরু করুন", "▶️ Start day {day}"),
"B_EXAM": ("📝 ফাইনাল পরীক্ষা", "📝 Final exam"),
"EXAM_LOCKED": ("🔒 ৩০ দিন শেষ করলে পরীক্ষা খুলবে।", "🔒 Finish all 30 days to open the exam."),
"DAY_LOCKED": ("🔒 আগের দিনের পাঠ শেষ করুন।", "🔒 Finish the previous day first."),
"LESSON_MAKING": ("📖 দিন {day}-এর পাঠ তৈরি করছি…", "📖 Preparing day {day}…"),
"B_DONE": ("✅ পাঠ শেষ করেছি", "✅ I finished this lesson"),
"DONE_OK": ("🎉 দিন {day} সম্পন্ন!", "🎉 Day {day} completed!"),
"EXAM_PASS": ("🎉 অভিনন্দন! আপনি পাস করেছেন: {score}/{total}", "🎉 Congratulations, you passed: {score}/{total}"),
"EXAM_FAIL": ("📚 {score}/{total}। পাস করতে {need} লাগবে। আবার পড়ে চেষ্টা করুন।", "📚 {score}/{total}. You need {need} to pass. Revise and try again."),
"REVIEW": ("ভুল হওয়া প্রশ্নের সঠিক উত্তর:", "Correct answers for the ones you missed:"),
"PIN": ("📌 আপনার কোর্সের অগ্রগতি। এই মেসেজটি unpin বা delete করবেন না।", "📌 Your course progress. Please do not unpin or delete this message."),
}


def __getattr__(name: str) -> str:
    if name not in _T:
        raise AttributeError(name)
    return _T[name][LANG.get() == "en"]


def get(name: str) -> str:
    return __getattr__(name)
