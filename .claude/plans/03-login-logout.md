# Plan: Step 3 — Login and Logout

Source spec: `.claude/specs/03-login-and-logout.md` (the requested `03-login-logout.md` doesn't exist; this is the only step-03 spec).
Intended save location: `.claude/plan/03-login-logout.md` (copy there once plan mode ends).

## Context
`/login` only renders a form and `/logout` is a placeholder. Registration (Step 2) creates users but nobody can sign in. This step adds session-based authentication so later steps (profile, expenses) know who the user is. No DB changes, no new dependencies.

## Files to modify
1. `app.py`
2. `templates/login.html`
3. `templates/base.html`

## Steps

### 1. `app.py`
- Imports: add `session` to the `flask` import; add `check_password_hash` to the `werkzeug.security` import.
- After `app = Flask(__name__)`: `app.secret_key = os.environ.get("SECRET_KEY", "dev-only-insecure-key")` (add `import os`).
- Replace the `/login` route with `methods=["GET", "POST"]`:
  - GET: if `session.get("user_id")` redirect to `url_for("profile")`, else render `login.html`.
  - POST: `email = request.form.get("email","").strip().lower()`, `password = request.form.get("password","")`.
  - Local `fail()` helper mirroring `register()`: renders `login.html` with `error="Invalid email or password."` and `email=email`, status 400. Used for empty fields, unknown email, and wrong password (same message for all).
  - Lookup: `conn.execute("SELECT id, password_hash FROM users WHERE email = ?", (email,)).fetchone()` inside try/finally closing the connection (same pattern as `register()`).
  - If row and `check_password_hash(row["password_hash"], password)`: `session.clear()`, `session["user_id"] = row["id"]`, redirect to `url_for("profile")`.
- Implement `/logout`: `session.clear()`; `redirect(url_for("landing"))`. Remove the "coming in Step 3" string (marker goes away because the step is now implemented). Move it out of the placeholder section, near `/login`.
- Leave `/profile`, `/expenses/*` placeholders and their markers untouched. No `next` redirect.

### 2. `templates/login.html`
- Form `action="{{ url_for('login') }}"`.
- Add `value="{{ email or '' }}"` on the email input; password input unchanged (never repopulated). Keep `{{ error }}` block.

### 3. `templates/base.html`
- In `.nav-links`: `{% if session.get('user_id') %}` show `<a href="{{ url_for('logout') }}">Sign out</a>` `{% else %}` keep existing Sign in / Get started links `{% endif %}`. Flask exposes `session` to templates automatically.

## Reuse
- `get_db()` from `database/db.py` (Row factory already set, so `row["id"]` works).
- Error-rendering pattern and `.auth-error` markup from `register()` / `register.html`.
- Seeded demo user `demo@spendly.com` / `demo123` for testing.

## Verification
Run `python app.py` (port 5001), then:
1. `GET /login` → 200 form; logged in as demo → redirects to `/profile` ("Step 4" placeholder text).
2. Login `demo@spendly.com` / `demo123` → 302 to `/profile`; navbar shows "Sign out" only.
3. Login with `  Demo@Spendly.com ` → succeeds.
4. Register a new user, then log in with it → succeeds.
5. Wrong password, unknown email, empty fields → 400 with "Invalid email or password." (no session cookie set); email field retained, password empty.
6. While logged in, `GET /login` → redirect to `/profile`.
7. `GET /logout` → redirect to `/`, navbar back to Sign in / Get started; `/logout` while logged out also redirects without error.
8. Grep new code to confirm no SQL string formatting and no hardcoded hex values.
Optionally script steps 1–7 with Flask's test client / pytest-flask (`tests/test_auth.py`).
