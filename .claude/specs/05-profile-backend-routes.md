# Spec: Profile Backend Routes

## Overview
Step 4 delivered a working `/profile` page, but all of its data access is inline in the view and the page can only show an all-time summary. This step builds out the backend behind the profile page: the database queries move into reusable helper functions in `database/db.py`, and the profile gains an optional date-range filter (`?from=YYYY-MM-DD&to=YYYY-MM-DD`) that scopes the totals, category breakdown and recent expenses. It also adds a logged-in JSON endpoint, `GET /profile/summary`, that returns the same summary data so the page (and later steps) can consume it without scraping HTML. Adding, editing and deleting expenses remain Steps 7–9.

## Depends on
- Step 1 — Database setup (`get_db()`, `users` and `expenses` tables, seed data)
- Step 3 — Login and logout (`session["user_id"]`)
- Step 4 — Profile design (`/profile` view and `templates/profile.html`)

## Routes
- `GET /profile` — existing route; now accepts optional `from` and `to` query params (ISO dates) to filter the summary — logged-in
- `GET /profile/summary` — returns JSON `{total, count, categories: [{category, total, count, pct}], recent: [{id, date, category, description, amount}]}` for the session user, honouring the same `from`/`to` params — logged-in; returns 401 JSON `{"error": "Not logged in"}` when logged out (no redirect)

No other new routes. `/expenses/add`, `/expenses/<id>/edit` and `/expenses/<id>/delete` stay placeholders with their "coming in Step N" markers.

## Database changes
No schema changes. Add read-only helper functions to `database/db.py` (all take an open connection or open/close their own, matching existing style):
- `get_user(user_id)` — returns `id, name, email, created_at` (never `password_hash`) or `None`
- `get_expense_stats(user_id, date_from=None, date_to=None)` — `total` and `count`
- `get_category_breakdown(user_id, date_from=None, date_to=None)` — rows grouped by category, ordered by total descending
- `get_recent_expenses(user_id, date_from=None, date_to=None, limit=10)` — newest first (`ORDER BY date DESC, id DESC`)

Date bounds are applied as optional `AND date >= ?` / `AND date <= ?` clauses built from fixed SQL fragments with bound parameters — never string-formatted values.

## Templates
- **Create:** none
- **Modify:**
  - `templates/profile.html` — add a small filter form (From, To, Apply, Clear) using `GET`; show the active range in the header of the summary; show an empty-state message when the range matches no expenses

## Files to change
- `database/db.py` — add the query helpers above
- `app.py` — refactor `/profile` to use the helpers, parse/validate `from`/`to`, add `/profile/summary`
- `templates/profile.html` — filter form and range display
- `static/css/style.css` — styles for the filter form using existing CSS variables
- `tests/test_profile.py` — extend coverage

## Files to create
- `tests/test_profile_routes.py` — tests for the filter and the JSON endpoint

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — never build SQL with string formatting of values
- Passwords hashed with werkzeug (this step reads no passwords; never select, render, return or log `password_hash`)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Validate `from`/`to` with `datetime.strptime(value, "%Y-%m-%d")`; an invalid or empty value is ignored (treated as no bound) rather than raising an error; if `from` > `to`, swap or ignore consistently and document which
- Scope every query with `WHERE user_id = ?` using the session user id
- Keep totals and the category breakdown computed in SQL, not Python loops; no expenses means total `0`
- `/profile` keeps redirecting to `/login` when logged out (no `next` parameter); `/profile/summary` returns 401 JSON instead
- A session `user_id` that no longer exists is cleared via `session.clear()`; `/profile` redirects to `/login`, `/profile/summary` returns 401
- Use `jsonify` for JSON output; amounts returned as numbers, not preformatted strings
- Always close DB connections (try/finally)
- Do not change the schema or the behaviour of `/register`, `/login`, `/logout`
- Do not touch the `/expenses/*` placeholders or their "coming in Step N" markers

## Definition of done
- [ ] `/profile` with no query params renders exactly the same all-time data as before (demo user: 8 expenses totalling 381.24)
- [ ] `/profile?from=2026-12-05&to=2026-12-12` (adjusted to the seed month) shows only expenses in that inclusive range, and totals and categories match
- [ ] An invalid date such as `?from=garbage` does not error and is ignored
- [ ] A range matching no expenses shows zero totals and the empty-state message
- [ ] The filter form retains the entered From/To values and "Clear" returns to the unfiltered page
- [ ] `GET /profile/summary` while logged in returns 200 JSON with `total`, `count`, `categories` and `recent`, matching the HTML page
- [ ] `GET /profile/summary` while logged out returns 401 with `{"error": "Not logged in"}`
- [ ] `/profile/summary` honours `from`/`to` the same way as `/profile`
- [ ] A second user only ever sees their own data on both routes
- [ ] A session for a deleted user is cleared (302 to `/login` for `/profile`, 401 for `/profile/summary`)
- [ ] No response or template contains the password hash
- [ ] New CSS uses variables only; no hex values
- [ ] No SQL string formatting of values in the new code
- [ ] `/expenses/*` placeholders still return their "coming in Step N" strings
- [ ] `pytest` passes and `python app.py` starts without errors
