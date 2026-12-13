# Sir English AI

আপনার আগের বটের একই token দিয়ে চলে। নতুন বট বা নতুন AI account লাগে না।

## ১. গঠন (architecture)
`Telegram → handlers → assistant → Groq API`, পাশে ফাইল পড়া (`files`), ফাইল বানানো (`documents`)
ও SQLite স্মৃতি (`memory`)। ভারী কাজ আলাদা thread-এ চলে, তাই বট আটকে থাকে না।

## ২. ফোল্ডার
সব ফাইল একই জায়গায় রাখা (Android থেকে আপলোড সহজ করার জন্য):

    bot.py            শুরু করার ফাইল (polling / webhook)
    handlers.py       Telegram কমান্ড ও মেসেজ
    assistant.py      কথোপকথন, ফাইল-প্রশ্নোত্তর, ডকুমেন্ট লেখা
    ai.py             Groq: chat, OCR, speech-to-text, text-to-speech, retry
    files.py          PDF/DOCX/XLSX/CSV/TXT পড়া, chunking, search
    documents.py      PDF/DOCX/TXT তৈরি
    menu.py           বোতাম-মেনু, বোর্ড প্রশ্ন, কুইজ
    courses.py        ৩০ দিনের কোর্স ও পরীক্ষা
    progress.py       অগ্রগতি সংরক্ষণ (pinned message)
    avatar.png        বটের প্রোফাইল ছবি
    intent.py         সাধারণ ভাষা থেকে কাজ বোঝা
    memory.py         ইতিহাস (SQLite)
    access.py         অনুমতি ও throttling
    config.py         environment variables
    texts.py          বাংলা বার্তা
    download_fonts.py ফন্ট নামায়
    requirements.txt  .python-version  render.yaml  .env.example  .gitignore

## ৩. Environment variables
| নাম | কাজ | default |
|---|---|---|
| TELEGRAM_BOT_TOKEN | বটের token (আবশ্যক; BOT_TOKEN বা TELEGRAM_TOKEN নামেও চলে) | — |
| GROQ_API_KEY | Groq key (আবশ্যক) | — |
| ADMIN_IDS | অ্যাডমিন ID, কমা দিয়ে | খালি |
| ALLOWED_USER_IDS | শুধু এরা ব্যবহার করতে পারবে; খালি = সবাই | খালি |
| ADMIN_ONLY | true হলে শুধু অ্যাডমিন | false |
| RATE_LIMIT_PER_MINUTE | প্রতি user প্রতি মিনিটে অনুরোধ | 10 |
| GROQ_MODEL | মূল মডেল | openai/gpt-oss-120b |
| GROQ_FALLBACK_MODEL | মূলটি সীমায় আটকালে | openai/gpt-oss-20b |
| GROQ_VISION_MODEL | OCR ও ছবি (Preview মডেল) | qwen/qwen3.8-27b |
| GROQ_STT_MODEL | ভয়েস থেকে লেখা | whisper-large-v3 |
| STT_LANGUAGE | যেমন bn বা en; খালি = নিজে ধরবে | খালি |
| GROQ_TTS_MODEL / GROQ_TTS_VOICE | ইংরেজি অডিও (Preview) | orpheus-v1-english / troy |
| REASONING_EFFORT | low / medium / high | low |
| GROQ_TPM | আপনার account-এর tokens per minute | 8000 |
| MAX_OUTPUT_TOKENS / DOC_MAX_TOKENS | উত্তর / ডকুমেন্টের দৈর্ঘ্য | 2500 / 5000 |
| HISTORY_MESSAGES | কতগুলো মেসেজ মনে রাখবে | 12 |
| MAX_FILE_MB | ফাইল সীমা (সর্বোচ্চ 20) | 15 |
| MAX_PDF_PAGES / OCR_MAX_PAGES | পৃষ্ঠা সীমা | 300 / 8 |
| SUMMARY_MAX_CHUNKS | বড় ফাইলের কত অংশ বিশ্লেষণ | 12 |
| BOT_MODE | auto / polling / webhook | auto |
| WEBHOOK_URL | Render-এর বাইরে webhook ঠিকানা | খালি |
| DATA_DIR / FONT_DIR | ডেটা / ফন্ট ফোল্ডার | ./data, ./fonts |
| LOG_LEVEL | লগের মাত্রা | INFO |
| COURSE_LOCK | true: পরীক্ষায় পাস না করলে পরের লেভেল বন্ধ | true |

আপনার Telegram ID জানতে: ADMIN_ONLY=true দিয়ে বটে মেসেজ দিন, উত্তরে ID দেখাবে; তারপর সেটি ADMIN_IDS-এ বসান।

## বোতাম, ভাষা ও কোর্স
- `/start` দিলে প্রথমে বাংলা/English বাছাই, তারপর মেনু। ভাষা বদলাতে `/language`।
- কোর্সের পাঠ প্রথমবার AI তৈরি করে, পরে সবাই একই পাঠ পায় (restart না হওয়া পর্যন্ত)।
- অগ্রগতি আপনার chat-এর একটি pinned মেসেজে রাখা হয়; সেটি unpin/delete করবেন না।
- কুইজ ও বোর্ড-ধাঁচের প্রশ্ন AI-তৈরি, ভুল থাকতে পারে; আসল বোর্ড প্রশ্ন নয়।
- প্রোফাইল ছবি: @BotFather → /setuserpic → আপনার বট → `avatar.png` (photo হিসেবে পাঠান)।
- সবুজ header ও নীল টিক কোড দিয়ে দেওয়া যায় না; header-এর রং ব্যবহারকারীর Telegram theme ঠিক করে।

## ৪. GitHub-এ আপলোড (Android)
1. ZIP ফাইলটি ফোনের Files অ্যাপে Extract করুন। Hidden files দেখানো চালু করুন।
2. ব্রাউজারে github.com → আপনার বটের repository (Chrome-এ "Desktop site" চালু করলে সুবিধা)।
3. আগে পুরোনো কোড বাঁচান: branch তালিকা থেকে `old-bot` নামে একটি branch বানান, তারপর `main`-এ ফিরুন।
4. **Add file → Upload files** → সব ফাইল একসাথে select → **Commit changes**।
5. `.python-version`, `.gitignore`, `.env.example` বাদ পড়লে **Add file → Create new file** দিয়ে হাতে বানান।
6. আসল token বা key কখনো GitHub-এ দেবেন না। আগে কোনোদিন দিয়ে থাকলে @BotFather-এ /revoke করে নতুন token নিন
   এবং Groq key বদলান।

## ৫. Render-এ deploy (আপনার বর্তমান service)
প্রথমে দেখুন আপনার service-টি কোন ধরনের (Dashboard-এ নামের পাশে লেখা থাকে)।

**Settings (দুই ধরনের জন্যই)**
- Build Command: `pip install -r requirements.txt && python download_fonts.py`
- Start Command: `python bot.py`
- Root Directory: খালি (ফাইলগুলো repository-র মূল জায়গায় থাকলে)
- Environment: `TELEGRAM_BOT_TOKEN`, `GROQ_API_KEY`, `ADMIN_IDS`, এবং `PYTHON_VERSION` = `3.13.5`

**Background Worker হলে:** `BOT_MODE=polling` দিন। (Worker-এর কোনো free plan নেই।)

**Web Service হলে:** `BOT_MODE` দেবেন না (auto)। বট webhook ব্যবহার করবে। Free plan-এ ১৫ মিনিট
কেউ না লিখলে service ঘুমায়; পরের মেসেজে জাগে, তবে উত্তর আসতে প্রায় এক মিনিট লাগতে পারে।
Web Service-কে Worker-এ রূপান্তর করা যায় না।

তারপর **Manual Deploy → Clear build cache & deploy**। Logs-এ `Starting in ... mode` দেখবেন।

**একটিই instance:** polling মোডে একই token দিয়ে অন্য কোথাও (পুরোনো service, ফোনের Termux,
Pydroid) বট চালু থাকলে বন্ধ করুন। Instance count = 1 রাখুন।

**ইতিহাস:** Render-এর disk অস্থায়ী, তাই restart বা deploy হলে কথোপকথন ও ফাইল মুছে যায়।
ধরে রাখতে paid service-এ persistent disk যোগ করে `DATA_DIR` সেই পথে দিন।

## ৬. পরীক্ষা
    /start
    /status
    /admin
    What is the difference between "since" and "for"?
    সালোকসংশ্লেষণ সহজ করে বোঝাও
    /pdf বাংলাদেশের ঋতু নিয়ে ২ পৃষ্ঠার নোট
    Create a detailed PDF about Artificial Intelligence
    এই উত্তরটা Word file করে দাও
    (একটি PDF পাঠান) তারপর: সারসংক্ষেপ দাও
    (ভয়েস মেসেজ পাঠান)
    /say Practice makes a man perfect.
    /new

বাংলা PDF খুলে যুক্তাক্ষর (ক্ষ, ন্ত্র) ও ই-কার ঠিক আছে কিনা অবশ্যই দেখে নিন।

## ৭. সমস্যা সমাধান
| লক্ষণ | সমাধান |
|---|---|
| Logs-এ `CONFLICT` | অন্য কোথাও একই token চলছে; বন্ধ করুন। Deploy-এর সময় কয়েক সেকেন্ড আসা স্বাভাবিক |
| `Missing environment variables` | Render → Environment দেখুন |
| `InvalidToken` | token ভুল বা revoke করা |
| API key বার্তা | GROQ_API_KEY নতুন করে বসান |
| মডেল পাওয়া যাচ্ছে না | console.groq.com/docs/models থেকে নতুন ID দিয়ে GROQ_MODEL বদলান |
| বারবার সীমা পূর্ণ | free plan ছোট; ছোট ফাইল দিন বা DOC_MAX_TOKENS কমান |
| বাংলা PDF-এর বদলে DOCX আসে | build log-এ `FAILED ...ttf` বা uharfbuzz error দেখুন, আবার deploy করুন |
| PDF-এর বাংলা লেখা ভাঙা পড়ে (Bijoy/SutonnyMJ) | ফাইল পাঠানোর পর `/ocr` |
| অডিও (/say) হয় না | Groq Console-এ TTS মডেলটি একবার Playground-এ খুলে কোনো শর্ত থাকলে মেনে নিন |
| Build-এ error | PYTHON_VERSION=3.13.5 দিন, Clear build cache & deploy |

## ৮. যা যা পারে না
- বাংলা text-to-speech নেই (Groq-এর TTS শুধু ইংরেজি ও সৌদি আরবি)।
- ইন্টারনেট থেকে তথ্য খোঁজে না; "research" মানে আপনার দেওয়া ফাইল ও মডেলের জ্ঞান।
- পুরোনো .doc / .xls পড়ে না।
- শুধু private chat-এ কাজ করে, group-এ নয়।
- একবারে একটি সক্রিয় ফাইল।
- বড় ফাইলের প্রশ্নে keyword search করে প্রাসঙ্গিক অংশ বেছে নেয়; কোনো অংশ বাদ যেতে পারে।

## Groq free plan সম্পর্কে
১৩ ডিসেম্বর ২০২৬-এর কাছাকাছি সময়ে প্রকাশিত তথ্য অনুযায়ী chat মডেলে প্রায় 30 request/মিনিট,
1,000/দিন, 8K token/মিনিট, 200K token/দিন। সীমা পুরো account-এর জন্য, অর্থাৎ সব user মিলিয়ে।
এই সীমার কারণে বড় ফাইলের সারসংক্ষেপ করতে কয়েক মিনিট (১২ অংশ হলে প্রায় ৪–৬ মিনিট) লাগতে পারে।
নিজের সীমা console.groq.com → Limits-এ দেখুন।
