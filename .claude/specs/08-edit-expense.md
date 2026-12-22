# Spec: Edit Expense

## Overview
Lets a logged-in user change an existing expense (amount, category, date, description) through a pre-filled form. It replaces the `/expenses/<id>/edit` placeholder (Step 8) and completes the "U" of the expense CRUD flow on top of the profile transaction list. Users can only edit their own expenses.

## Depends on
- Step 1 — Database setup (`expenses` table, `get_db`)
- Step 3 — Login and logout (session `user_id`)
- Step 5 — Profile backend routes (transaction list the Edit links live in)
- Step 7 — Add expense (shares the form fields, validation rules and `CATEGORIES`). Note: Step 7 lives on `feature/add-expense` and is not yet merged to `main`; merge it before implementing, or reuse its validation helper.

## Routes
- `GET /expenses/<int:id>/edit` — render the edit form pre-filled with the expense — logged-in (owner only)
- `POST /expenses/<int:id>/edit` — validate and update the expense, then redirect to `/profile` — logged-in (owner only)

Behaviour:
- Not logged in → redirect to `/login`.
- Expense does not exist or belongs to another user → 404 (do not reveal existence).
- Validation failure → re-render the form with HTTP 400, an error message and the submitted values retained.

## Database changes
No database changes. Uses existing `expenses` columns. Add to `database/db.py`:
- `get_expense(expense_id, user_id)` — returns the row only if it belongs to the user, else `None`
- `update_expense(expense_id, user_id, amount, category, date, description)` — `UPDATE ... WHERE id = ? AND user_id = ?`; returns whether a row was changed

## Templates
- **Create:** `templates/edit_expense.html` — form with amount, category (select from `CATEGORIES`), date, description; Save and Cancel (back to `/profile`) buttons; error display
- **Modify:** `templates/profile.html` — add an "Edit" link per row in the transaction history table, pointing to `url_for('edit_expense', id=e.id)`

## Files to change
- `app.py` — implement `edit_expense` (GET + POST), remove the "coming in Step 8" placeholder string
- `database/db.py` — add `get_expense` and `update_expense`
- `templates/profile.html` — Edit link per transaction row
- `static/css/style.css` — styles for the edit form and Edit link if the add-expense form styles can't be reused

## Files to create
- `templates/edit_expense.html`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Every query touching an expense must filter on both `id` and the session `user_id`
- Validation: amount is a number > 0; category is in `CATEGORIES`; date is a valid `YYYY-MM-DD` (reuse `_valid_date`); description optional and trimmed
- Use `abort(404)` for missing or foreign expenses
- Leave the delete placeholder's "coming in Step 9" marker untouched
- Use url_for for all links and form actions

## Definition of done
- [ ] Logged out, visiting `/expenses/1/edit` redirects to `/login`
- [ ] Logged in as demo user, each row on `/profile` has an Edit link that opens `/expenses/<id>/edit`
- [ ] The form is pre-filled with that expense's current amount, category, date and description
- [ ] Changing values and saving redirects to `/profile`, where the row, summary total and category breakdown show the new values
- [ ] Amount of `0`, negative or non-numeric shows an error, returns 400 and keeps the entered values; the DB row is unchanged
- [ ] An invalid category or invalid date shows an error and does not update the row
- [ ] Visiting `/expenses/9999/edit` returns 404
- [ ] Logged in as user B, editing user A's expense id returns 404 on both GET and POST, and A's data is unchanged
- [ ] Cancel returns to `/profile` without saving
- [ ] No hardcoded hex colours in new CSS; page extends `base.html`
