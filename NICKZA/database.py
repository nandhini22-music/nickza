"""
SQLite database helper for tracking English practice sessions.
"""

import sqlite3
import os
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "practice.db")


def get_connection():
    """Get a database connection with row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize the database schema."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            original_text TEXT NOT NULL,
            corrected_text TEXT NOT NULL,
            score INTEGER NOT NULL,
            mistakes_count INTEGER NOT NULL DEFAULT 0,
            mistakes_json TEXT DEFAULT '[]',
            difficulty TEXT DEFAULT 'medium',
            word_count INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()


def save_session(original_text, corrected_text, score, mistakes_count, mistakes_json="[]", difficulty="medium"):
    """Save a practice session to the database."""
    conn = get_connection()
    cursor = conn.cursor()
    word_count = len(original_text.split())
    cursor.execute("""
        INSERT INTO sessions (timestamp, original_text, corrected_text, score, mistakes_count, mistakes_json, difficulty, word_count)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        datetime.now().isoformat(),
        original_text,
        corrected_text,
        score,
        mistakes_count,
        mistakes_json,
        difficulty,
        word_count
    ))
    conn.commit()
    session_id = cursor.lastrowid
    conn.close()
    return session_id


def get_sessions(limit=50):
    """Retrieve recent practice sessions."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM sessions ORDER BY timestamp DESC LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_stats():
    """Calculate aggregated statistics."""
    conn = get_connection()
    cursor = conn.cursor()

    # Total sessions
    cursor.execute("SELECT COUNT(*) as total FROM sessions")
    total = cursor.fetchone()["total"]

    if total == 0:
        conn.close()
        return {
            "total_sessions": 0,
            "average_score": 0,
            "best_score": 0,
            "total_words": 0,
            "total_mistakes": 0,
            "current_streak": 0,
            "recent_scores": [],
            "improvement": 0,
            "sessions_today": 0
        }

    # Average and best score
    cursor.execute("SELECT AVG(score) as avg_score, MAX(score) as best_score FROM sessions")
    row = cursor.fetchone()
    avg_score = round(row["avg_score"], 1) if row["avg_score"] else 0
    best_score = row["best_score"] or 0

    # Total words and mistakes
    cursor.execute("SELECT SUM(word_count) as total_words, SUM(mistakes_count) as total_mistakes FROM sessions")
    row = cursor.fetchone()
    total_words = row["total_words"] or 0
    total_mistakes = row["total_mistakes"] or 0

    # Recent scores (last 20 sessions, oldest first for chart)
    cursor.execute("SELECT score, timestamp FROM sessions ORDER BY timestamp DESC LIMIT 20")
    recent = cursor.fetchall()
    recent_scores = [{"score": r["score"], "timestamp": r["timestamp"]} for r in reversed(recent)]

    # Improvement: compare average of last 5 vs first 5
    cursor.execute("SELECT score FROM sessions ORDER BY timestamp ASC LIMIT 5")
    first_five = [r["score"] for r in cursor.fetchall()]
    cursor.execute("SELECT score FROM sessions ORDER BY timestamp DESC LIMIT 5")
    last_five = [r["score"] for r in cursor.fetchall()]

    improvement = 0
    if len(first_five) >= 2 and len(last_five) >= 2:
        improvement = round(sum(last_five) / len(last_five) - sum(first_five) / len(first_five), 1)

    # Current streak (consecutive days with at least one session)
    cursor.execute("SELECT DISTINCT DATE(timestamp) as day FROM sessions ORDER BY day DESC")
    days = [r["day"] for r in cursor.fetchall()]
    streak = 0
    today = datetime.now().date()
    for i, day in enumerate(days):
        expected = (today - timedelta(days=i)).isoformat()
        if day == expected:
            streak += 1
        else:
            break

    # Sessions today
    today_str = datetime.now().date().isoformat()
    cursor.execute("SELECT COUNT(*) as cnt FROM sessions WHERE DATE(timestamp) = ?", (today_str,))
    sessions_today = cursor.fetchone()["cnt"]

    conn.close()
    return {
        "total_sessions": total,
        "average_score": avg_score,
        "best_score": best_score,
        "total_words": total_words,
        "total_mistakes": total_mistakes,
        "current_streak": streak,
        "recent_scores": recent_scores,
        "improvement": improvement,
        "sessions_today": sessions_today
    }


# Initialize on import
init_db()
