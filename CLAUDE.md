# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Spendly — a Flask expense-tracker app built as a step-by-step teaching project. Many parts are intentionally stubbed for students to implement.

## Commands

```bash
python -m venv venv && venv\Scripts\activate   # Windows; venv/ is gitignored
pip install -r requirements.txt
python app.py                                   # dev server, debug mode, http://localhost:5001
pytest                                          # pytest + pytest-flask (no tests exist yet)
pytest path/to/test_file.py::test_name          # single test
```

No linter or build step is configured.

## Architecture

- `app.py` — single Flask app; all routes live here. Implemented routes only render templates (`/`, `/register`, `/login`, `/terms`, `/privacy`). The routes `/logout`, `/profile`, `/expenses/add`, `/expenses/<id>/edit`, `/expenses/<id>/delete` are placeholders that return strings labelled with the tutorial step that should implement them (Steps 3–9).
- `database/db.py` — currently only a comment spec. Intended to provide `get_db()` (SQLite connection with `row_factory` and foreign keys enabled), `init_db()` (`CREATE TABLE IF NOT EXISTS`), and `seed_db()`. The SQLite file `expense_tracker.db` is gitignored.
- `templates/` — Jinja templates all extending `base.html` (navbar, `title`/`head`/`content` blocks, fonts DM Serif Display and DM Sans). Link with `url_for(...)`, including for static files.
- `static/css/style.css`, `static/js/main.js` — shared styling and scripts (e.g. the landing page's YouTube modal).

## Conventions

- Legal pages (`terms`, `privacy`) are themed to match the site and linked from the footer in `base.html`/landing.
- Keep placeholder routes' "coming in Step N" markers until the step is actually implemented.
