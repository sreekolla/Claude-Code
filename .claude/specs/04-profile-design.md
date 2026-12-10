# Spec: Profile Design

## Overview
Replace the `/profile` placeholder ("Profile page — coming in Step 4") with a real, login-protected page, designed to match the existing Spendly look (DM Serif Display / DM Sans, the current CSS variables). It shows the signed-in user's account details (name, email, member-since date) and a summary of their spending: total spent, number of expenses, a per-category breakdown, and a list of recent expenses. This is the page login already redirects to (Step 3), so it is the first screen a user sees after signing in. It reads the `users` and `expenses` tables created in Step 1 and relies on the session set up in Step 3. Adding, editing and deleting expenses remain later steps (7–9).

## Depends on
- Step 1 — Database setup (`get_db()`, `users` and `expenses` tables, seeded demo user with sample expenses)
- Step 2 — Registration (users exist)
- Step 3 — Login and logout (`session["user_id"]`, redirect to `/profile` after login)

## Routes
- `GET /profile` — render the profile page for the user in `session["user_id"]`; redirect to `/login` if not logged in — logged-in (already exists as a placeholder, now implemented)

No other new routes. `/expenses/add`, `/expenses/<id>/edit` and `/expenses/<id>/delete` stay placeholders with their "coming in Step N" markers.

## Database changes
No database changes. The existing tables in `database/db.py` are sufficient:
- `users` (`id`, `name`, `email`, `password_hash`, `created_at`)
- `expenses` (`id`, `user_id`, `amount`, `category`, `date`, `description`, `created_at`)

Read-only queries only. Never select or expose `password_hash` to the template.

## Templates
- **Create:**
  - `templates/profile.html` — extends `base.html`; sections for account details, spending summary (total + count), category breakdown, and a recent expenses table with an empty state
- **Modify:**
  - `templates/base.html` — when logged in, add a "Profile" link (`url_for('profile')`) to the navbar next to "Sign out"

## Files to change
- `app.py` — implement the `/profile` view (session guard, user lookup, summary queries, render `profile.html`)
- `templates/base.html` — add the "Profile" navbar link for logged-in users
- `static/css/style.css` — add profile page styles using the existing CSS variables

## Files to create
- `templates/profile.html`
- `tests/test_profile.py` (pytest-flask tests for the definition-of-done items below)

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — never build SQL with string formatting
- Passwords hashed with werkzeug (this step reads no passwords; never select, render or log `password_hash`)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Guard the route: if `session.get("user_id")` is falsy, `redirect(url_for("login"))`. Do not add a `next` parameter (avoids open-redirect risk)
- If the session holds a `user_id` that no longer exists in `users`, call `session.clear()` and redirect to `/login`
- Scope every expenses query with `WHERE user_id = ?` using the session user id — a user must never see another user's expenses
- Compute totals and the category breakdown in SQL (`SUM`, `COUNT`, `GROUP BY category`), not by looping in Python; treat a user with no expenses as total `0`
- Recent expenses: newest first (`ORDER BY date DESC, id DESC`), limited to 10 rows
- Format amounts to two decimals in the template; rely on Jinja autoescaping, never use `|safe` on user-supplied fields (name, description)
- Always close the DB connection (try/finally), matching the style in `app.py` and `database/db.py`
- Do not modify the `database/db.py` schema, or the behaviour of `/register`, `/login` and `/logout`
- Do not touch the other placeholder routes or remove their "coming in Step N" markers; only the `/profile` placeholder is replaced

## Definition of done
- [ ] Visiting `/profile` while logged out redirects to `/login` (status 302)
- [ ] Logging in as `demo@spendly.com` / `demo123` lands on `/profile` with status 200 (no longer the placeholder text)
- [ ] The page shows the user's name, email, and member-since date
- [ ] The page never shows the password hash
- [ ] Total spent and expense count match the seeded demo data (8 expenses totalling 381.24)
- [ ] The category breakdown lists each category with its amount, and the amounts sum to the total
- [ ] The recent expenses list shows at most 10 rows, newest first, with date, category, description and amount
- [ ] A newly registered user with no expenses sees zero totals and an empty-state message, with no errors
- [ ] A second user's profile shows only their own expenses, never the demo user's
- [ ] A session pointing at a deleted user id is cleared and redirected to `/login`
- [ ] The navbar shows "Profile" and "Sign out" when logged in, and neither when logged out
- [ ] Styles use CSS variables only; no hex colour values appear in the new CSS rules
- [ ] The `/expenses/*` placeholders still return their "coming in Step N" strings
- [ ] No SQL string formatting appears in the new code
- [ ] App starts with `python app.py` without errors
