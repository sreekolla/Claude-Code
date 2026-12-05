# Spec: Registration

## Overview
Turn the render-only `/register` page into a working sign-up flow. A visitor submits name, email and password; the server validates the input, hashes the password with werkzeug, inserts a row into the existing `users` table, and redirects to `/login`. This is the first auth feature after the database layer (Step 1) and must exist before login/logout (Step 3) can authenticate anyone.

## Depends on
- Step 1 — Database setup (`get_db()`, `init_db()`, `users` table with UNIQUE `email`)

## Routes
- `GET /register` — render the registration form — public (already exists)
- `POST /register` — validate form, create user, redirect to `/login` — public (extends the existing route by adding `methods=["GET", "POST"]`)

No other new routes.

## Database changes
No database changes. The existing `users` table (`id`, `name`, `email` UNIQUE NOT NULL, `password_hash`, `created_at`) in `database/db.py` is sufficient.

## Templates
- **Create:** none
- **Modify:**
  - `templates/register.html` — keep the existing `{{ error }}` block; change the form `action` to `{{ url_for('register') }}`; re-populate `name` and `email` inputs from submitted values after an error (never the password); set `minlength="8"` on the password input.

## Files to change
- `app.py` — accept POST on `/register`, add validation and insert logic, import `request`, `redirect`, `url_for`, `generate_password_hash`
- `templates/register.html` — as described above

## Files to create
- None (optional: `tests/test_registration.py` for pytest-flask tests)

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — never build SQL with string formatting
- Passwords hashed with werkzeug (`generate_password_hash`); never store or log plaintext
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Trim `name` and `email`; lower-case `email` before storing and checking
- Validation (re-render `register.html` with `error` and HTTP 400 on failure):
  - name, email and password are all required
  - email contains `@` and a domain part (simple check, no new library)
  - password is at least 8 characters
  - duplicate email shows "An account with that email already exists" — detect via `sqlite3.IntegrityError` on the UNIQUE constraint, not a racy pre-check alone
- Always close the DB connection (try/finally), matching `database/db.py` style
- On success redirect (302) to `url_for('login')`; do not log the user in (sessions arrive in Step 3)
- Do not touch the placeholder routes or remove their "coming in Step N" markers

## Definition of done
- [ ] `GET /register` still renders the form with status 200
- [ ] Submitting valid name, email and an 8+ character password redirects to `/login`
- [ ] A new row exists in `users` with the lower-cased email and a `password_hash` that is not the plaintext (starts with `scrypt:` or `pbkdf2:`)
- [ ] The new user's password verifies with `check_password_hash`
- [ ] Registering the same email again (including different casing) re-renders the form with the duplicate-email error and creates no second row
- [ ] Registering `demo@spendly.com` is rejected as a duplicate
- [ ] Empty fields, an invalid email, or a password under 8 characters each show an error and create no row
- [ ] After an error the name and email fields keep their values; the password field is empty
- [ ] No SQL string formatting appears in the new code
- [ ] App starts with `python app.py` without errors
