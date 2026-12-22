import math
import os
import sqlite3
from datetime import date, datetime

from flask import Flask, abort, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import (
    CATEGORIES,
    add_expense as db_add_expense,
    get_category_breakdown,
    get_db,
    get_expense,
    get_expense_stats,
    get_recent_expenses,
    get_user,
    init_db,
    seed_db,
    update_expense as db_update_expense,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-insecure-key")

with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Profile helpers (Step 5)                                            #
# ------------------------------------------------------------------ #

def _valid_date(value):
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return value
    except (TypeError, ValueError):
        return None


def _parse_range(args):
    """Read optional ?from= / ?to= ISO dates. Invalid or empty -> None.
    If from > to the two bounds are swapped."""
    date_from = _valid_date(args.get("from", "").strip())
    date_to = _valid_date(args.get("to", "").strip())
    if date_from and date_to and date_from > date_to:
        date_from, date_to = date_to, date_from
    return date_from, date_to


def _session_user():
    """Return the logged-in user row, or None (clearing a stale session)."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    user = get_user(user_id)
    if user is None:
        session.clear()
    return user


# === SECTION: transaction history ===
def _recent_for(user_id, date_from, date_to):
    rows = get_recent_expenses(user_id, date_from, date_to)
    return [
        {
            "id": r["id"],
            "date": r["date"],
            "category": r["category"],
            "description": r["description"],
            "amount": r["amount"],
        }
        for r in rows
    ]
# === END SECTION: transaction history ===


# === SECTION: summary stats ===
def _stats_for(user_id, date_from, date_to):
    row = get_expense_stats(user_id, date_from, date_to)
    return {"total": row["total"], "count": row["count"]}
# === END SECTION: summary stats ===


# === SECTION: category breakdown ===
def _categories_for(user_id, date_from, date_to):
    rows = get_category_breakdown(user_id, date_from, date_to)
    grand = sum(r["total"] for r in rows)
    return [
        {
            "category": r["category"],
            "total": r["total"],
            "count": r["count"],
            "pct": round(100 * r["total"] / grand) if grand else 0,
        }
        for r in rows
    ]
# === END SECTION: category breakdown ===


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


def _valid_email(email):
    local, sep, domain = email.partition("@")
    return bool(local) and sep == "@" and "." in domain and not domain.startswith(".") \
        and not domain.endswith(".") and "@" not in domain and " " not in email


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    def fail(message):
        return render_template(
            "register.html", error=message, name=name, email=email
        ), 400

    if not name or not email or not password:
        return fail("Name, email and password are all required.")
    if not _valid_email(email):
        return fail("Please enter a valid email address.")
    if len(password) < 8:
        return fail("Password must be at least 8 characters.")

    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, generate_password_hash(password)),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return fail("An account with that email already exists.")
    finally:
        conn.close()

    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        if session.get("user_id"):
            return redirect(url_for("profile"))
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    def fail():
        return render_template(
            "login.html", error="Invalid email or password.", email=email
        ), 400

    if not email or not password:
        return fail()

    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, password_hash FROM users WHERE email = ?", (email,)
        ).fetchone()
    finally:
        conn.close()

    if row is None or not check_password_hash(row["password_hash"], password):
        return fail()

    session.clear()
    session["user_id"] = row["id"]
    return redirect(url_for("profile"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


def _member_since(created_at):
    """'2026-12-10 13:57:00' -> 'December 2026'; '' if missing or malformed."""
    try:
        return datetime.strptime(created_at[:10], "%Y-%m-%d").strftime("%B %Y")
    except (TypeError, ValueError):
        return ""


def _initials(name):
    parts = name.split()
    if not parts:
        return "?"
    return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()


def _profile_data(user_id, date_from, date_to):
    return {
        **_stats_for(user_id, date_from, date_to),
        "categories": _categories_for(user_id, date_from, date_to),
        "recent": _recent_for(user_id, date_from, date_to),
    }


@app.route("/profile")
def profile():
    user = _session_user()
    if user is None:
        return redirect(url_for("login"))

    date_from, date_to = _parse_range(request.args)
    data = _profile_data(user["id"], date_from, date_to)

    return render_template(
        "profile.html",
        user=user,
        initials=_initials(user["name"]),
        member_since=_member_since(user["created_at"]),
        date_from=date_from or "",
        date_to=date_to or "",
        filtered=bool(date_from or date_to),
        **data,
    )


@app.route("/profile/summary")
def profile_summary():
    user = _session_user()
    if user is None:
        return jsonify({"error": "Not logged in"}), 401

    date_from, date_to = _parse_range(request.args)
    return jsonify(_profile_data(user["id"], date_from, date_to))


@app.route("/analytics")
def analytics():
    if _session_user() is None:
        return redirect(url_for("login"))
    return render_template("analytics.html")


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

DESCRIPTION_MAX = 200


def _parse_expense_form(form):
    """Return (clean_values, error). error is None when the form is valid."""
    raw_amount = form.get("amount", "").strip()
    category = form.get("category", "")
    expense_date = form.get("date", "").strip()
    description = form.get("description", "").strip()

    try:
        amount = float(raw_amount)
    except ValueError:
        return None, "Please enter a valid amount."
    if not math.isfinite(amount) or amount <= 0:
        return None, "Amount must be greater than zero."
    if category not in CATEGORIES:
        return None, "Please choose a valid category."
    if not _valid_date(expense_date):
        return None, "Please enter a valid date."
    if len(description) > DESCRIPTION_MAX:
        return None, f"Description must be {DESCRIPTION_MAX} characters or fewer."

    return {
        "amount": round(amount, 2),
        "category": category,
        "date": expense_date,
        "description": description,
    }, None


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    user = _session_user()
    if user is None:
        return redirect(url_for("login"))

    if request.method == "GET":
        return render_template(
            "add_expense.html",
            categories=CATEGORIES,
            form={"date": date.today().isoformat()},
        )

    clean, error = _parse_expense_form(request.form)
    if error:
        return render_template(
            "add_expense.html",
            categories=CATEGORIES,
            form=request.form,
            error=error,
        ), 400

    db_add_expense(
        user["id"],
        clean["amount"],
        clean["category"],
        clean["date"],
        clean["description"],
    )
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
def edit_expense(id):
    user = _session_user()
    if user is None:
        return redirect(url_for("login"))

    expense = get_expense(id, user["id"])
    if expense is None:
        abort(404)

    if request.method == "GET":
        return render_template(
            "edit_expense.html",
            categories=CATEGORIES,
            form=dict(expense),
            expense_id=id,
        )

    clean, error = _parse_expense_form(request.form)
    if error:
        return render_template(
            "edit_expense.html",
            categories=CATEGORIES,
            form=request.form,
            expense_id=id,
            error=error,
        ), 400

    if not db_update_expense(
        id,
        user["id"],
        clean["amount"],
        clean["category"],
        clean["date"],
        clean["description"],
    ):
        abort(404)
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
