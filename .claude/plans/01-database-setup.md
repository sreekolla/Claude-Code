# Plan: 01 – Database Setup

## Context
`database/db.py` is a comment-only stub and `app.py` has no DB wiring. Spec `.claude/specs/01-database-setup.md` asks for a working SQLite data layer (`get_db`, `init_db`, `seed_db`) that all later steps (auth, profile, expenses) build on. No new routes, packages or files.

## Files to change
- `database/db.py` – implement the three functions (replace the stub comments)
- `app.py` – add imports and startup calls

## `database/db.py`
- Imports: `sqlite3`, `os`, `datetime.date`, `werkzeug.security.generate_password_hash`.
- `DB_PATH = os.path.join(<project root>, "expense_tracker.db")`, built from `__file__` so it doesn't depend on the CWD. `expense_tracker.db` is already gitignored (CLAUDE.md); the spec allows this name.
- `CATEGORIES = [Food, Transport, Bills, Health, Entertainment, Shopping, Other]`, kept as a module constant for the seed data and for later steps.
- `get_db()`: `sqlite3.connect(DB_PATH)`, set `row_factory = sqlite3.Row`, run `PRAGMA foreign_keys = ON`, return the connection. The caller closes it.
- `init_db()`: in one connection, `executescript` with two `CREATE TABLE IF NOT EXISTS` statements, then commit and close.
  - `users`: id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created_at TEXT DEFAULT (datetime('now')).
  - `expenses`: id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id), amount REAL NOT NULL, category TEXT NOT NULL, date TEXT NOT NULL, description TEXT, created_at TEXT DEFAULT (datetime('now')).
- `seed_db()`:
  1. `SELECT COUNT(*) FROM users`. If it is above 0, close and return (idempotent).
  2. Insert the demo user (Demo User / demo@spendly.com / `generate_password_hash("demo123")`) with a `?` parameterized query. Take `cursor.lastrowid` as the user id.
  3. `executemany` 8 expenses with `?` placeholders. They cover all 7 categories, with one category (Food) used twice. Float amounts. Dates are `date.today().replace(day=N).isoformat()` with N between 1 and 28, so they are always valid and in YYYY-MM-DD format within the current month.
  4. Commit and close. Wrap steps 2–3 in one transaction so a failure leaves no partial seed.
- No f-strings or `%` formatting in any SQL.

## `app.py`
- Add `from database.db import get_db, init_db, seed_db` (`get_db` is imported per the spec, even though it isn't used until later steps).
- After `app = Flask(__name__)`, add:
  ```python
  with app.app_context():
      init_db()
      seed_db()
  ```
- Placeholder routes and their "coming in Step N" strings stay untouched (CLAUDE.md convention).
- Check that `database/` can be imported as a package. If there is no `database/__init__.py`, Python's namespace packages should still work, but I'll confirm when running.

## Verification
1. `python app.py` starts without errors and `expense_tracker.db` appears in the project root.
2. Run a short script with `python -I`, or `python -c`, that checks:
   - both tables exist (`sqlite_master`) with the right columns (`PRAGMA table_info`)
   - 1 user, 8 expenses, and `password_hash` does not equal "demo123"
   - every category in the fixed list appears at least once, and all dates start with the current `YYYY-MM`
   - calling `init_db()` and `seed_db()` again leaves the counts at 1 and 8
   - inserting a duplicate email raises `sqlite3.IntegrityError`
   - inserting an expense with `user_id=999` raises `sqlite3.IntegrityError` (foreign keys enforced)
3. Load `/`, `/login`, `/register` in the dev server and confirm they still return 200.
4. Check the spec's Definition of Done list item by item.
5. Run `pytest`. No tests exist yet, so it should collect nothing.

## Delivery note
Plan mode only lets me write to this plan file. After approval, I'll also copy it to `.claude/plans/01-database-setup.md` in the repo, as you asked, then start the implementation.
