import os
import sqlite3
from datetime import date

from werkzeug.security import generate_password_hash

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "expense_tracker.db",
)

CATEGORIES = [
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
]


def get_db():
    """Return a SQLite connection with dict-like rows and foreign keys enforced."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create all tables if they don't exist. Safe to call repeatedly."""
    conn = get_db()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT NOT NULL,
                email         TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at    TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL REFERENCES users(id),
                amount      REAL NOT NULL,
                category    TEXT NOT NULL,
                date        TEXT NOT NULL,
                description TEXT,
                created_at  TEXT DEFAULT (datetime('now'))
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def seed_db():
    """Insert a demo user and sample expenses once. No-op if users exist."""
    conn = get_db()
    try:
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
            return

        today = date.today()

        def day(n):
            return today.replace(day=n).isoformat()

        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Demo User", "demo@spendly.com", generate_password_hash("demo123")),
        )
        user_id = cur.lastrowid

        expenses = [
            (user_id, 12.50, "Food", day(1), "Lunch at cafe"),
            (user_id, 45.00, "Food", day(9), "Groceries"),
            (user_id, 18.75, "Transport", day(3), "Metro card top-up"),
            (user_id, 120.00, "Bills", day(5), "Electricity bill"),
            (user_id, 60.00, "Health", day(7), "Pharmacy"),
            (user_id, 25.00, "Entertainment", day(12), "Movie tickets"),
            (user_id, 89.99, "Shopping", day(15), "New shoes"),
            (user_id, 10.00, "Other", day(18), "Miscellaneous"),
        ]
        conn.executemany(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            expenses,
        )
        conn.commit()
    finally:
        conn.close()


def add_expense(user_id, amount, category, date, description):
    """Insert an expense for a user and return the new row id."""
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, date, description),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_expense(expense_id, user_id):
    """Return the expense row only if it belongs to the user, else None."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, amount, category, date, description "
            "FROM expenses WHERE id = ? AND user_id = ?",
            (expense_id, user_id),
        ).fetchone()
    finally:
        conn.close()


def update_expense(expense_id, user_id, amount, category, date, description):
    """Update a user's expense. Return True if a row was changed."""
    conn = get_db()
    try:
        cur = conn.execute(
            "UPDATE expenses SET amount = ?, category = ?, date = ?, description = ? "
            "WHERE id = ? AND user_id = ?",
            (amount, category, date, description, expense_id, user_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


# ------------------------------------------------------------------ #
# Profile query helpers (Step 5)                                    #
# ------------------------------------------------------------------ #

def get_user(user_id):
    """Return id, name, email, created_at for a user (never password_hash), or None."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()


# === DB HELPER: transaction history ===
def get_recent_expenses(user_id, date_from=None, date_to=None, limit=10):
    sql = ("SELECT id, date, category, description, amount "
           "FROM expenses WHERE user_id = ?")
    params = [user_id]
    if date_from:
        sql += " AND date >= ?"
        params.append(date_from)
    if date_to:
        sql += " AND date <= ?"
        params.append(date_to)
    sql += " ORDER BY date DESC, id DESC LIMIT ?"
    params.append(limit)
    conn = get_db()
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()
# === END DB HELPER: transaction history ===


# === DB HELPER: summary stats ===
def get_expense_stats(user_id, date_from=None, date_to=None):
    sql = "SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS count FROM expenses WHERE user_id = ?"
    params = [user_id]
    if date_from:
        sql += " AND date >= ?"
        params.append(date_from)
    if date_to:
        sql += " AND date <= ?"
        params.append(date_to)
    conn = get_db()
    try:
        return conn.execute(sql, params).fetchone()
    finally:
        conn.close()
# === END DB HELPER: summary stats ===


# === DB HELPER: category breakdown ===
def get_category_breakdown(user_id, date_from=None, date_to=None):
    sql = ("SELECT category, SUM(amount) AS total, COUNT(*) AS count "
           "FROM expenses WHERE user_id = ?")
    params = [user_id]
    if date_from:
        sql += " AND date >= ?"
        params.append(date_from)
    if date_to:
        sql += " AND date <= ?"
        params.append(date_to)
    sql += " GROUP BY category ORDER BY total DESC"
    conn = get_db()
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()
# === END DB HELPER: category breakdown ===
