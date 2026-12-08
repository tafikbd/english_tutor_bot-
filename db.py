import sqlite3
from datetime import datetime, timezone
from .config import DATABASE_PATH

def connect():
    con = sqlite3.connect(DATABASE_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with connect() as con:
        con.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, first_name TEXT, created_at TEXT, last_seen TEXT)")
        con.execute("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, role TEXT, content TEXT, created_at TEXT)")
        con.execute("CREATE TABLE IF NOT EXISTS stats (user_id INTEGER PRIMARY KEY, messages INTEGER DEFAULT 0, quizzes INTEGER DEFAULT 0, correct INTEGER DEFAULT 0)")

def touch_user(user_id, first_name):
    now = datetime.now(timezone.utc).isoformat()
    with connect() as con:
        con.execute("INSERT INTO users(user_id,first_name,created_at,last_seen) VALUES(?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET first_name=excluded.first_name,last_seen=excluded.last_seen", (user_id, first_name or "Learner", now, now))
        con.execute("INSERT OR IGNORE INTO stats(user_id) VALUES(?)", (user_id,))

def save_message(user_id, role, content):
    now = datetime.now(timezone.utc).isoformat()
    with connect() as con:
        con.execute("INSERT INTO messages(user_id,role,content,created_at) VALUES(?,?,?,?)", (user_id, role, content, now))
        if role == "user":
            con.execute("UPDATE stats SET messages=messages+1 WHERE user_id=?", (user_id,))

def get_history(user_id, limit=12):
    with connect() as con:
        rows = con.execute("SELECT role,content FROM messages WHERE user_id=? ORDER BY id DESC LIMIT ?", (user_id, limit)).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

def clear_history(user_id):
    with connect() as con:
        con.execute("DELETE FROM messages WHERE user_id=?", (user_id,))

def get_stats(user_id):
    with connect() as con:
        row = con.execute("SELECT messages,quizzes,correct FROM stats WHERE user_id=?", (user_id,)).fetchone()
    return dict(row) if row else {"messages": 0, "quizzes": 0, "correct": 0}

def record_quiz(user_id, correct):
    with connect() as con:
        con.execute("UPDATE stats SET quizzes=quizzes+1, correct=correct+? WHERE user_id=?", (int(correct), user_id))
