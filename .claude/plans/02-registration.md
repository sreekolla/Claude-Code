# Plan: Step 2 — Registration

## Context
`/register` currently only renders a form (`app.py`), and the form POSTs to a route that doesn't accept POST. Step 2 makes sign-up work: validate input, hash the password, insert into the existing `users` table, redirect to `/login`. Login/logout (Step 3) depends on users existing. Spec: `.claude/specs/02-registration.md`. Branch: `feature/registration`.

Findings from exploration:
- `database/db.py` already has `get_db()` (Row factory, FKs on) and a `users` table with `email UNIQUE NOT NULL` — no schema change.
- `templates/register.html` already renders `{{ error }}` in `.auth-error` (styled at `static/css/style.css:508`) and uses `.form-group`/`.form-input`/`.btn-submit`. No CSS changes needed.
- `app.py` imports only `Flask, render_template`; no `secret_key` (not needed: no flash/session in this step).
- No `tests/` dir exists; pytest + pytest-flask are in `requirements.txt`.

## Changes

### 1. `app.py`
- Extend imports: `request`, `redirect`, `url_for` from flask; `sqlite3`; `generate_password_hash` from `werkzeug.security`.
- Change `@app.route("/register")` to `methods=["GET", "POST"]`.
- GET: render `register.html` as today.
- POST flow:
  1. Read `name`, `email`, `password` from `request.form`; strip `name` and `email`; lower-case `email`.
  2. Validate in order, stopping at first failure: all required → email has `@` with non-empty local and domain parts (simple check, e.g. domain contains a `.`) → password length >= 8.
  3. On failure: `render_template("register.html", error=msg, name=name, email=email), 400`.
  4. Open `get_db()`; `INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)` with `generate_password_hash(password)`; commit; all in try/except/finally that closes the connection.
  5. Catch `sqlite3.IntegrityError` → re-render with 400 and "An account with that email already exists" (UNIQUE constraint is the source of truth, avoiding a check-then-insert race).
  6. On success: `redirect(url_for("login"))` (302). No session/login.
- Leave all placeholder routes and their "coming in Step N" strings untouched (per CLAUDE.md).

### 2. `templates/register.html`
- Form `action="{{ url_for('register') }}"` (replace hard-coded `/register`).
- `value="{{ name or '' }}"` on name input and `value="{{ email or '' }}"` on email input (Jinja autoescapes). Password input never re-populated.
- Add `minlength="8"` to password input.
- Keep extending `base.html`; no hardcoded hex colors.

### 3. Optional: `tests/test_registration.py` (pytest-flask)
Only if the user wants tests; spec lists it as optional. Would need a fixture that points `DB_PATH` at a temp file (monkeypatch `database.db.DB_PATH`), calls `init_db()`, and uses the `client` fixture. Cases: GET 200; valid POST → 302 to `/login` and row with hashed password verified by `check_password_hash`; duplicate email (incl. different case); `demo@spendly.com` rejected; empty field, bad email, short password → 400 and no row; name/email repopulated on error.

## Verification
1. `python app.py`, open http://localhost:5001/register → form renders (200).
2. Submit a valid user → lands on `/login`. Check DB: `python -c "import sqlite3;print(sqlite3.connect('expense_tracker.db').execute('select email,password_hash from users').fetchall())"` → lower-cased email, hash starts with `scrypt:`/`pbkdf2:`.
3. Re-submit same email in different case, and `demo@spendly.com` → duplicate-email error, row count unchanged.
4. Submit empty name, `foo` as email, 7-char password → each shows an error, no new row, name/email retained, password blank.
5. `grep` the new code for f-strings/`%`/`.format` inside SQL → none.
6. `pytest` if tests were added.
7. Note: the working-tree `expense_tracker.db` is tracked by git, so manual testing dirties it; restore with `git checkout expense_tracker.db` before committing.
