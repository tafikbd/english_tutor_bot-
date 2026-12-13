# Sir English Bot — Groq AI Upgrade

এই প্রজেক্টটি Telegram-এর আগের Sir English Bot-এ Groq AI যুক্ত করার একটি নতুন Python implementation।

## ফিচার
- বাংলা/ইংরেজি সাধারণ AI chat
- কথোপকথনের সীমিত context memory (`/new` দিয়ে reset)
- PDF, DOCX, TXT, MD ফাইল থেকে text extract ও analysis
- `/pdf বিষয়`, `/docx বিষয়`, `/txt বিষয়` দিয়ে ফাইল তৈরি
- Telegram chat-এ তৈরি ফাইল ফেরত পাঠানো

## গুরুত্বপূর্ণ: পুরোনো Render service-এ চালানোর আগে
একই Telegram bot token দিয়ে একই সময়ে একাধিক polling process চালানো যাবে না। পুরোনো bot service চালু থাকলে সেটি বন্ধ/replace করে এই কোড চালাতে হবে, অথবা পুরোনো কোডে এই ফিচারগুলো merge করতে হবে। একই bot token-এর polling conflict হতে পারে।

## GitHub / Render
1. এই ফাইলগুলো তোমার `sir-english-bot` repository-তে যোগ করো।
2. পুরোনো Render service-টি একই service হিসেবে রাখো; নতুন service তৈরি করার প্রয়োজন নেই।
3. Render-এর Build Command: `pip install -r requirements.txt`
4. Start Command: `python bot.py`
5. Environment Variables যোগ করো:
   - `TELEGRAM_BOT_TOKEN` = আগের Sir English Bot token
   - `GROQ_API_KEY` = তোমার Groq API key
   - `GROQ_MODEL` = `llama-3.3-70b-versatile` অথবা তোমার Groq account-এ উপলভ্য chat model
6. Deploy করো।

যদি Render-এ service type Web Service হয়, সেটিকে Worker-এ রূপান্তর করতে না পারলে Render Dashboard-এ একই service-এর বর্তমান ধরন অনুযায়ী deployment configure করো। Telegram polling bot-এর জন্য Background Worker উপযুক্ত। নতুন service বানানোর আগে বর্তমান service type পরীক্ষা করো।

## নিরাপত্তা
- API key বা Telegram token কখনো source code-এ বসাবে না।
- Render Environment-এ secret হিসেবে রাখবে।
- ব্যক্তিগত ব্যবহারের জন্য `ALLOWED_USERS` environment variable-এ নিজের Telegram numeric user ID বসাতে পারো; একাধিক ID কমা দিয়ে আলাদা করো। ফাঁকা রাখলে বট যে কেউ ব্যবহার করতে পারবে।
- API usage ও Telegram file-size limit মাথায় রাখো।

## বাংলা PDF ফন্ট
বাংলা অক্ষর PDF-এ ঠিকভাবে দেখাতে লাইসেন্স-অনুমোদিত Unicode Bengali TTF font `fonts/NotoSansBengali.ttf` পথে যোগ করো। ফন্ট না থাকলে PDF-এ বাংলা অক্ষর ঠিকভাবে নাও দেখা যেতে পারে। DOCX/TXT-তে এই সমস্যা নেই।

## সীমাবদ্ধতা
- স্ক্যান করা/image-only PDF-এ OCR যোগ করা হয়নি।
- এই সংস্করণে voice message transcription ও TTS যোগ করা হয়নি।
- Render filesystem-এ তৈরি অস্থায়ী ফাইল সঙ্গে সঙ্গে Telegram-এ পাঠানো হয়; স্থায়ী file library নেই।
- বড় ফাইলের content সীমিত অংশ পর্যন্ত বিশ্লেষণ করা হয়।
