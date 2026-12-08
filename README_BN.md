# SIR ENGLISH AI — Android Setup

## এই প্রথম runnable version-এ
- Telegram menu and six learning modes
- Groq AI teacher with recent conversation context
- Bangla/English learning and translation
- Grammar, vocabulary, writing, conversation modes
- SQLite message history and basic progress
- MCQ quiz

## Android setup (Termux)
1. F-Droid থেকে Termux install করো।
2. Termux-এ চালাও:
   `pkg update -y && pkg upgrade -y`
   `pkg install python unzip nano -y`
3. ZIP Downloads folder-এ রাখো। তারপর:
   `termux-setup-storage`
   `cd ~/storage/downloads`
   `unzip sir_english_ai.zip`
   `cd sir_english_ai`
4. Dependencies:
   `pip install -r requirements.txt`
5. Config:
   `cp .env.example .env`
   `nano .env`
6. `.env`-এ BotFather থেকে পাওয়া Telegram token এবং Groq API key বসাও। Save: Ctrl+O, Enter; Exit: Ctrl+X.
7. Run:
   `python main.py`
8. Telegram-এ নিজের bot খুলে `/start` পাঠাও।

## Token সংগ্রহ
Telegram-এ @BotFather → /newbot → নির্দেশনা অনুসরণ করে token নাও।
Groq API key Groq Console থেকে নাও। কোনো secret key কাউকে পাঠিও না।

## বন্ধ করা
Termux-এ Ctrl+C চাপো।

## গুরুত্বপূর্ণ
- Termux চালু ও internet সংযুক্ত না থাকলে bot চলবে না। ফোনের battery optimization বন্ধ রাখতে হতে পারে।
- ২৪/৭ চালাতে Python-supported cloud host/VPS দরকার।
- Bot সবার জন্য free রাখা হয়েছে, কিন্তু Groq API-র free quota/rate limits এবং model availability পরিবর্তিত হতে পারে; unlimited free usage নিশ্চিত নয়।
- Voice, OCR, PDF processing, full exam engine, admin dashboard এই starter build-এ এখনো নেই; পরের ধাপে যোগ হবে।
