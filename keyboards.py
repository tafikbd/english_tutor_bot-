from telegram import InlineKeyboardButton, InlineKeyboardMarkup

def main_menu():
    rows = [
      [InlineKeyboardButton("🤖 AI Teacher", callback_data="mode:teacher"), InlineKeyboardButton("🌐 Translation", callback_data="mode:translate")],
      [InlineKeyboardButton("📚 Grammar", callback_data="mode:grammar"), InlineKeyboardButton("📖 Vocabulary", callback_data="mode:vocabulary")],
      [InlineKeyboardButton("✍️ Writing", callback_data="mode:writing"), InlineKeyboardButton("💬 Conversation", callback_data="mode:conversation")],
      [InlineKeyboardButton("🧠 Quick Quiz", callback_data="quiz"), InlineKeyboardButton("📊 My Progress", callback_data="progress")],
      [InlineKeyboardButton("🧹 Clear AI Memory", callback_data="clear")]
    ]
    return InlineKeyboardMarkup(rows)

def back_menu():
    return InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Main Menu", callback_data="home")]])
