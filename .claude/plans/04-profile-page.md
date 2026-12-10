# Plan 04 — Profile Page (Step 4)

> Final home: `.claude/plans/04-profile-page.md` (same folder as plans 01–03). Plan mode only lets me write this file, so the first action after approval is to copy it there.

## Context
`/profile` in `app.py` is still a placeholder string ("Profile page — coming in Step 4"), yet login (Step 3) already redirects users to it. This plan implements `.claude/specs/04-profile-design.md`: a login-protected page showing the user's account details and a spending summary (total, count, per-category breakdown, 10 most recent expenses). The design follows the `spendly-ui-designer` skill (`.claude/skills/frontend-design/SKILLS.md`): reuse the existing tokens and components, card-based layout, 8px-grid spacing, tabular figures for amounts, right-aligned numeric columns, row hover, mobile-safe tables, one primary accent.

Branch: `feature/profile-design` (already created; spec file `.claude/specs/04-profile-design.md` is still untracked).

## Decisions (where the spec, CLAUDE.md and the skill pull in different directions)
1. **Tokens: reuse, don't adopt the skill's defaults.** The skill's `#6366F1` palette, 12/16px radii and system font apply only "when you have no existing reference". Spendly has one, so use `--ink*`, `--paper*`, `--accent`, `--border*`, `--radius-sm/md/lg`, `--font-display`, `--font-body`. Follow `.auth-card` / `.feature-card` (white card, 1px `--border`, `--radius-md`).
2. **No Lucide / no new external script.** The skill's icons need a CDN `<script>` in `base.html`; the spec scopes `base.html` to a single navbar link, and the brand already uses the `◈` glyph. Use text and CSS only. (Easy follow-up if you want icons.)
3. **One accent for category bars (`--accent`), not per-category colours.** Satisfies the skill's "one primary accent" rule and the spec's "no hex in new CSS". `style.css` currently hardcodes hex in the landing section; new rules must not copy that.
4. **Bar widths use an inline `style="width: N%"`** with a server-computed number. It's the only inline style and a data value, not a colour.
5. **Tests:** pytest-flask with a temp database (see Step 6). `stash@{0}` already contains earlier `tests/conftest.py` and `tests/test_profile.py`, plus earlier `app.py`/`db.py`/CSS edits. Read them for reference (`git show 'stash@{0}^3:tests/conftest.py'`) but write fresh against this spec. Do not `git stash pop` (it would dirty the tree and collide with these files).

## Implementation steps

### 1. `app.py` — replace the `/profile` placeholder
Keep the route at the same position/decorator; remove only its placeholder string. Leave `/expenses/*` placeholders and their "coming in Step N" markers untouched. Imports already present: `get_db`, `session`, `redirect`, `url_for`, `render_template`.

```
user_id = session.get("user_id")
if not user_id: return redirect(url_for("login"))
conn = get_db()
try:
    user  = SELECT id, name, email, created_at FROM users WHERE id = ?          -- never password_hash
    if user is None: session.clear(); return redirect(url_for("login"))
    stats = SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS count
            FROM expenses WHERE user_id = ?
    cats  = SELECT category, SUM(amount) AS total, COUNT(*) AS count
            FROM expenses WHERE user_id = ? GROUP BY category ORDER BY total DESC
    recent= SELECT id, date, category, description, amount
            FROM expenses WHERE user_id = ? ORDER BY date DESC, id DESC LIMIT 10
finally: conn.close()
```
- All queries parameterised with `(user_id,)`; every expenses query has `WHERE user_id = ?`.
- Small helpers in `app.py` (next to `_valid_email`): `_member_since(created_at)` turns `'YYYY-MM-DD HH:MM:SS'` into e.g. `"December 2026"` (return `""` on None/parse error), and an initials helper for the avatar.
- Per-category bar percentage: `round(100 * cat_total / total)` when `total > 0`, else 0. Pass `user`, `member_since`, `initials`, `total`, `count`, `categories` (as dicts with `pct`), `recent` to `render_template("profile.html", ...)`.

### 2. `templates/profile.html` (new, extends `base.html`)
`{% block title %}Profile — Spendly{% endblock %}`, content in `<section class="profile">` with a `.profile-inner` container (max-width `var(--max-width)`):
- **Header card:** initials avatar, `<h1 class="profile-name">` (`--font-display`), email, "Member since {{ member_since }}".
- **Stat row (2 cards):** "Total spent" (`{{ '%.2f'|format(total) }}`, tabular-nums) and "Expenses" (`{{ count }}`).
- **Category breakdown card:** one row per category: name, amount, count, track + `--accent` bar. Empty state when no categories.
- **Recent expenses card:** table with Date, Category, Description, Amount (right-aligned). Wrap in a scroll container. Empty state: "No expenses yet" message.
- Autoescape everywhere; no `|safe`. Never reference `password_hash`. Do not add add/edit/delete links (Steps 7–9).

### 3. `templates/base.html` — navbar
In the `{% if session.get('user_id') %}` branch, add `<a href="{{ url_for('profile') }}">Profile</a>` before "Sign out". Nothing else changes (note: existing CSS already hides non-CTA nav links under 600px; that's existing behaviour, out of scope).

### 4. `static/css/style.css` — append a "Profile page" section
New block before the "Responsive" section, using the file's comment-banner style and a `.profile-*` prefix so nothing leaks:
- `.profile` padding `3rem 2rem 5rem`; `.profile-inner` max-width + centered; vertical gap 1.5rem.
- `.profile-card` = white `--paper-card`, `1px solid var(--border)`, `--radius-md`, padding `1.5rem`.
- `.profile-header` flex row; `.profile-avatar` circle (3.5rem) with `--accent-light` background, `--accent` text, `--font-display`.
- `.profile-stats` 2-column grid; `.profile-stat-value` `--font-display` ~2rem; `font-variant-numeric: tabular-nums`.
- `.profile-cat-row` grid (name | track | amount); `.profile-bar-track` `--paper-warm`, 8px high, fully rounded; `.profile-bar` `--accent`.
- `.profile-table` full width, `th` muted small caps, `td` with `border-bottom: 1px solid var(--border-soft)`, `tbody tr:hover { background: var(--paper) }`, `.num` right-aligned + tabular-nums; `.profile-table-wrap { overflow-x: auto }`.
- Responsive: `@media (max-width: 768px)` stack stats and tighten padding; `@media (max-width: 600px)` smaller horizontal padding (matches the file's existing breakpoints).
- **No hex values and no new tokens** in these rules; colours only via existing `var(--…)`.

### 5. Seed/DB
No schema change, no edits to `database/db.py`. Seed: 8 expenses for `demo@spendly.com`, total **381.24** (12.50 + 45.00 + 18.75 + 120.00 + 60.00 + 25.00 + 89.99 + 10.00).

### 6. Tests — `tests/conftest.py`, `tests/test_profile.py`
- **conftest:** `app` fixture imports `app`, monkeypatches `database.db.DB_PATH` to `tmp_path/"test.db"` (`get_db()` reads the global at call time), then runs `init_db()` + `seed_db()`; `client` fixture. Helper to log in via `client.post("/login", ...)`. Note: importing `app.py` runs `init_db()/seed_db()` once against the real `expense_tracker.db` at import time; the fixture must not depend on that DB.
- **test_profile.py** (one test per Definition-of-done item that is testable):
  logged-out → 302 to `/login`; demo login → 200 and not the placeholder text; name/email/member-since shown; `password_hash`/`pbkdf2`/`scrypt` absent from the body; total `381.24` and count `8`; breakdown contains all 6 seeded categories and amounts sum to the total; ≤ 10 recent rows newest-first (insert 12 extra expenses); new user with no expenses → 200, `0.00`, empty-state text; second user never sees the demo user's descriptions; session with a nonexistent `user_id` → cleared + 302 to `/login`; navbar shows "Profile"/"Sign out" only when logged in; `/expenses/add|/1/edit|/1/delete` still return their "coming in Step N" strings.

## Critical files
- `app.py` — `/profile` view (+ two small helpers)
- `templates/profile.html` — new
- `templates/base.html` — navbar link
- `static/css/style.css` — new `.profile-*` section
- `tests/conftest.py`, `tests/test_profile.py` — new
- Reused as-is: `database/db.get_db`, existing session handling from Step 3, `.auth-card`/`.feature-card` visual patterns

## Gotchas
- `expense_tracker.db` is **tracked in git** (shows as modified) even though CLAUDE.md says it's gitignored. Running the app or tests can modify it. **Do not stage it** when committing.
- Don't remove "coming in Step N" markers other than the `/profile` one.
- Line endings: Git warns LF→CRLF on this machine; harmless, but don't reformat files.

## Verification
1. `pytest tests/test_profile.py` — all pass; then `pytest` (whole suite).
2. `python app.py` → http://localhost:5001: logged out `/profile` redirects to `/login`; sign in as `demo@spendly.com` / `demo123` → lands on the profile page showing 381.24 total, 8 expenses, 6 categories, 8 recent rows newest-first.
3. Register a new user, sign in: zero totals and empty states, no errors.
4. Check at ~1200px, ~768px and ~375px widths: stats stack, table scrolls horizontally, no overflow.
5. `grep -nE '#[0-9a-fA-F]{3,6}' ` over only the new `.profile-*` block → no matches; `grep -n 'password_hash' templates/profile.html` → none; confirm no f-string/`%`/`.format` SQL in the new view.
6. `git status` before committing: confirm `expense_tracker.db` is **not** staged; commit the spec, plan, code and tests on `feature/profile-design`.
