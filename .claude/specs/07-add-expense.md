# Spec: Add Expense

## Overview
Spendly can display expenses on the profile page but users can only see seeded data. This step implements the Step 7 placeholder `/expenses/add`: a logged-in user fills in a form (amount, category, date, description) and the expense is saved to the `expenses` table, after which they are returned to their profile where it appears in the totals, category breakdown and recent list. Editing and deleting remain Steps 8–9.

## Depends on
- Step 1 — Database setup (`get_db()`, `expenses` table, `CATEGORIES`)
- Step 3 — Login and logout (`session["user_id"]`)
- Step 4/5 — Profile page and backend routes (where the new expense shows up)

## Routes
- `GET /expenses/add` — render the add-expense form (date defaults to today) — logged-in; logged-out users are redirected to `/login`
- `POST /expenses/add` — validate and insert the expense for the session user, then redirect to `/profile` — logged-in; logged-out users are redirected to `/login`

`/expenses/<id>/edit` and `/expenses/<id>/delete` stay placeholders with their "coming in Step N" markers.

## Database changes
No schema changes. Add one helper to `database/db.py`:
- `add_expense(user_id, amount, category, date, description)` — inserts a row with a parameterised query, commits, returns the new row id; always closes the connection (try/finally)

Reuse the existing `CATEGORIES` list from `database/db.py` for the dropdown and for validation.

## Templates
- **Create:** `templates/add_expense.html` — form with Amount (number, step 0.01, min 0.01), Category (select from `CATEGORIES`), Date (date input), Description (optional text), Save and Cancel (links to `/profile`). Shows an error message and retains entered values on validation failure.
- **Modify:**
  - `templates/profile.html` — add an "Add expense" button linking to `url_for('add_expense')`

## Files to change
- `app.py` — replace the `/expenses/add` placeholder with a GET/POST view; remove its "coming in Step 7" marker only once implemented
- `database/db.py` — add `add_expense()`
- `templates/profile.html` — "Add expense" link
- `static/css/style.css` — form styles using existing variables (reuse `.auth-*`/`.btn-*` patterns where possible)

## Files to create
- `templates/add_expense.html`
- `tests/test_add_expense.py`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug (this step touches no passwords)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Use `_session_user()` for the auth check; redirect to `login` when it returns `None`
- Always take `user_id` from the session, never from form data
- Validate server-side: amount parses as a number, is finite and > 0; category is in `CATEGORIES`; date passes `_valid_date()`; description is trimmed and optional (cap at a sensible length, e.g. 200 characters)
- On validation failure return the form with HTTP 400, an error message and the submitted values retained; do not insert
- On success redirect (POST/redirect/GET) to `profile`
- Store amount as a float rounded to 2 decimals
- Jinja autoescaping must remain on; never mark user input `|safe`
- Do not change the schema or the behaviour of `/register`, `/login`, `/logout`, `/profile`, `/analytics`
- Do not touch the edit/delete placeholders or their markers

## Definition of done
- [ ] Logged out, visiting `/expenses/add` (GET or POST) redirects to `/login`
- [ ] Logged in, `/expenses/add` shows the form with today's date prefilled and all 7 categories listed
- [ ] The profile page has an "Add expense" button that opens the form
- [ ] Submitting valid data redirects to `/profile`, and the new expense appears in recent expenses, the total and count, and the category breakdown
- [ ] Submitting with an empty, zero, negative or non-numeric amount shows an error, returns 400, and inserts nothing
- [ ] An invalid category or invalid date shows an error and inserts nothing
- [ ] On an error the entered values are retained in the form
- [ ] Description is optional; an expense with no description saves successfully
- [ ] The expense is saved under the session user; another user does not see it
- [ ] HTML in the description (e.g. `<script>`) is displayed escaped, not executed
- [ ] New CSS uses variables only; no hex values
- [ ] No SQL string formatting of values in the new code
- [ ] `/expenses/<id>/edit` and `/expenses/<id>/delete` still return their "coming in Step N" strings
- [ ] `pytest` passes and `python app.py` starts without errors
