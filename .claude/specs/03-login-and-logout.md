# Spec: Login and Logout

## Overview
Turn the render-only `/login` page into a working sign-in flow and replace the `/logout` placeholder with a real sign-out. A visitor submits email and password; the server looks up the user, verifies the password hash with werkzeug, stores the user id in the Flask session, and redirects to `/profile`. Logout clears the session and redirects to the landing page. This builds on registration (Step 2), which creates the accounts that can now authenticate, and introduces sessions that later steps (profile, expenses) rely on to know who the user is.

## Depends on
- Step 1 — Database setup (`get_db()`, `users` table, seeded `demo@spendly.com` / `demo123`)
- Step 2 — Registration (users with hashed passwords; `/register` redirects to `/login`)

## Routes
- `GET /login` — render the sign-in form; redirect to `/profile` if already logged in — public (already exists)
- `POST /login` — validate credentials, set `session["user_id"]`, redirect to `/profile` — public (extends the existing route with `methods=["GET", "POST"]`)
- `GET /logout` — clear the session, redirect to `/` — logged-in (harmless if not logged in; just redirects) (already exists as a placeholder, now implemented)

No other new routes. `/profile` stays a placeholder ("coming in Step 4"); login redirects to it.

## Database changes
No database changes. The existing `users` table (`id`, `name`, `email` UNIQUE, `password_hash`, `created_at`) in `database/db.py` is sufficient.

## Templates
- **Create:** none
- **Modify:**
  - `templates/login.html` — change form `action` to `{{ url_for('login') }}`; re-populate the `email` input from the submitted value after an error (never the password); keep the existing `{{ error }}` block.
  - `templates/base.html` — navbar is session-aware: when `session.user_id` is set show a "Sign out" link (`url_for('logout')`) instead of "Sign in" / "Get started"; otherwise keep the current links.

## Files to change
- `app.py` — set `app.secret_key`; import `session`; accept POST on `/login` with credential check; implement `/logout`; import `check_password_hash`
- `templates/login.html` — as described above
- `templates/base.html` — as described above

## Files to create
- None (optional: `tests/test_auth.py` for pytest-flask tests)

## New dependencies
No new dependencies (Flask's built-in `session` and werkzeug are already installed).

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — never build SQL with string formatting
- Passwords hashed with werkzeug; verify with `check_password_hash`, never compare plaintext, never store or log passwords
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Secret key: read from the `SECRET_KEY` environment variable with a clearly-named dev fallback; do not commit a production secret
- Trim and lower-case `email` before lookup (matches how registration stores it)
- Use a single generic error for any failure ("Invalid email or password.") so unknown email and wrong password are indistinguishable; re-render `login.html` with `error` and HTTP 400. Empty fields use the same re-render path.
- Store only `user_id` in the session; call `session.clear()` before setting it on login to avoid session fixation
- Always close the DB connection (try/finally), matching `database/db.py` style
- On success redirect (302) to `url_for('profile')`; on logout call `session.clear()` and redirect to `url_for('landing')`
- Do not touch the other placeholder routes or remove their "coming in Step N" markers (`/profile`, `/expenses/*`)
- Do not add redirect-to-`next` behaviour (avoids open-redirect risk)

## Definition of done
- [ ] `GET /login` renders the form with status 200 when logged out
- [ ] Logging in as `demo@spendly.com` / `demo123` redirects to `/profile`
- [ ] Email matching is case-insensitive and ignores surrounding whitespace (`  Demo@Spendly.com `)
- [ ] A user registered via `/register` can immediately log in with the same credentials
- [ ] A wrong password and an unknown email both show "Invalid email or password." with status 400 and set no session
- [ ] Empty email or password shows an error and sets no session
- [ ] After a failed attempt the email field keeps its value; the password field is empty
- [ ] After login the navbar shows "Sign out" and hides "Sign in" / "Get started"
- [ ] Visiting `/login` while logged in redirects to `/profile`
- [ ] `/logout` clears the session, redirects to `/`, and the navbar shows "Sign in" / "Get started" again
- [ ] `/logout` when not logged in still redirects to `/` without error
- [ ] No SQL string formatting appears in the new code
- [ ] App starts with `python app.py` without errors
