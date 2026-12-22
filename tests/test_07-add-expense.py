import re
from datetime import date

import pytest

from database import db as db_module

URL = "/expenses/add"


def _count(user_id=None):
    conn = db_module.get_db()
    try:
        if user_id is None:
            return conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
        return conn.execute(
            "SELECT COUNT(*) FROM expenses WHERE user_id = ?", (user_id,)
        ).fetchone()[0]
    finally:
        conn.close()


def _demo_id():
    conn = db_module.get_db()
    try:
        return conn.execute(
            "SELECT id FROM users WHERE email = ?", ("demo@spendly.com",)
        ).fetchone()[0]
    finally:
        conn.close()


def _valid(**over):
    data = {
        "amount": "12.50",
        "category": db_module.CATEGORIES[0],
        "date": "2026-01-15",
        "description": "Unique test lunch",
    }
    data.update(over)
    return data


# ---------- auth guards ----------

def test_add_expense_get_logged_out_redirects_to_login(client):
    resp = client.get(URL)
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_add_expense_post_logged_out_redirects_and_inserts_nothing(client):
    before = _count()
    resp = client.post(URL, data=_valid())
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]
    assert _count() == before


# ---------- GET form ----------

def test_get_form_logged_in_returns_200(client, login):
    login()
    assert client.get(URL).status_code == 200


def test_get_form_prefills_today(client, login):
    login()
    html = client.get(URL).get_data(as_text=True)
    assert date.today().isoformat() in html


def test_get_form_lists_all_seven_categories(client, login):
    login()
    html = client.get(URL).get_data(as_text=True)
    assert len(db_module.CATEGORIES) == 7
    for c in db_module.CATEGORIES:
        assert c in html


def test_get_form_has_fields_and_cancel_link(client, login):
    login()
    html = client.get(URL).get_data(as_text=True)
    for name in ("amount", "category", "date", "description"):
        assert f'name="{name}"' in html
    assert 'step="0.01"' in html
    assert "/profile" in html


def test_profile_has_add_expense_link(client, login):
    login()
    html = client.get("/profile").get_data(as_text=True)
    assert 'href="/expenses/add"' in html


# ---------- happy path ----------

def test_valid_post_redirects_to_profile(client, login):
    login()
    resp = client.post(URL, data=_valid())
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/profile")


def test_valid_post_inserts_row_for_session_user(client, login):
    login()
    uid = _demo_id()
    before = _count(uid)
    client.post(URL, data=_valid(amount="12.5"))
    assert _count(uid) == before + 1
    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT * FROM expenses WHERE user_id = ? AND description = ?",
            (uid, "Unique test lunch"),
        ).fetchone()
    finally:
        conn.close()
    assert row is not None
    assert row["amount"] == 12.5
    assert row["category"] == db_module.CATEGORIES[0]
    assert row["date"] == "2026-01-15"


def test_amount_rounded_to_two_decimals(client, login):
    login()
    client.post(URL, data=_valid(amount="10.456", description="rounding"))
    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT amount FROM expenses WHERE description = 'rounding'"
        ).fetchone()
    finally:
        conn.close()
    assert row["amount"] == 10.46 or row["amount"] == 10.45


def test_user_id_from_session_not_form(client, login, make_user):
    other = make_user()
    login()
    client.post(URL, data=_valid(user_id=str(other), description="spoof"))
    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT user_id FROM expenses WHERE description = 'spoof'"
        ).fetchone()
    finally:
        conn.close()
    assert row is not None
    assert row["user_id"] == _demo_id()


def test_new_expense_visible_on_profile(client, login):
    login()
    client.post(URL, data=_valid(description="VisibleOnProfileXYZ"))
    html = client.get("/profile").get_data(as_text=True)
    assert "VisibleOnProfileXYZ" in html


def test_new_expense_changes_total_on_profile(client, login):
    login()
    before = client.get("/profile").get_data(as_text=True)
    client.post(URL, data=_valid(amount="777.00"))
    after = client.get("/profile").get_data(as_text=True)
    assert "777" not in before
    assert "777" in after


def test_description_optional_empty(client, login):
    login()
    uid = _demo_id()
    before = _count(uid)
    resp = client.post(URL, data=_valid(description=""))
    assert resp.status_code == 302
    assert _count(uid) == before + 1


def test_description_omitted_entirely(client, login):
    login()
    uid = _demo_id()
    before = _count(uid)
    data = _valid()
    del data["description"]
    resp = client.post(URL, data=data)
    assert resp.status_code == 302
    assert _count(uid) == before + 1


def test_other_user_does_not_see_expense(client, login, make_user):
    make_user(email="other@example.com", password="password1")
    login()
    client.post(URL, data=_valid(description="PrivateItemQQQ"))
    client.get("/logout")
    login(email="other@example.com", password="password1")
    html = client.get("/profile").get_data(as_text=True)
    assert "PrivateItemQQQ" not in html


# ---------- validation ----------

@pytest.mark.parametrize(
    "amount", ["", "0", "0.00", "-5", "-0.01", "abc", "1e999", "inf", "nan", "   "]
)
def test_invalid_amount_returns_400_and_inserts_nothing(client, login, amount):
    login()
    before = _count()
    resp = client.post(URL, data=_valid(amount=amount))
    assert resp.status_code == 400
    assert _count() == before


def test_missing_amount_returns_400(client, login):
    login()
    before = _count()
    data = _valid()
    del data["amount"]
    resp = client.post(URL, data=data)
    assert resp.status_code == 400
    assert _count() == before


@pytest.mark.parametrize("category", ["", "NotACategory", "food", "<b>x</b>"])
def test_invalid_category_returns_400_and_inserts_nothing(client, login, category):
    login()
    before = _count()
    resp = client.post(URL, data=_valid(category=category))
    assert resp.status_code == 400
    assert _count() == before


@pytest.mark.parametrize(
    "bad_date", ["", "not-a-date", "2026-13-01", "2026-02-30", "01/02/2026", "2026-1-1x"]
)
def test_invalid_date_returns_400_and_inserts_nothing(client, login, bad_date):
    login()
    before = _count()
    resp = client.post(URL, data=_valid(date=bad_date))
    assert resp.status_code == 400
    assert _count() == before


def test_error_response_shows_message(client, login):
    login()
    resp = client.post(URL, data=_valid(amount="-5"))
    html = resp.get_data(as_text=True)
    assert resp.status_code == 400
    # Form is re-rendered (not a redirect) with some error text
    assert 'name="amount"' in html
    assert re.search(r"error|invalid|must|required|please", html, re.I)


def test_values_retained_on_amount_error(client, login):
    login()
    cat = db_module.CATEGORIES[2]
    resp = client.post(
        URL,
        data=_valid(
            amount="-5", category=cat, date="2026-03-04", description="keep me please"
        ),
    )
    html = resp.get_data(as_text=True)
    assert resp.status_code == 400
    assert "-5" in html
    assert "2026-03-04" in html
    assert "keep me please" in html
    assert re.search(r'<option[^>]*value="%s"[^>]*selected' % re.escape(cat), html) or \
        re.search(r'<option[^>]*selected[^>]*value="%s"' % re.escape(cat), html)


def test_values_retained_on_category_error(client, login):
    login()
    resp = client.post(
        URL, data=_valid(category="Bogus", amount="42.00", description="retained desc")
    )
    html = resp.get_data(as_text=True)
    assert resp.status_code == 400
    assert "42.00" in html
    assert "retained desc" in html


def test_values_retained_on_date_error(client, login):
    login()
    resp = client.post(
        URL, data=_valid(date="garbage", amount="9.99", description="date desc")
    )
    html = resp.get_data(as_text=True)
    assert resp.status_code == 400
    assert "9.99" in html
    assert "date desc" in html


def test_description_is_trimmed(client, login):
    login()
    client.post(URL, data=_valid(description="   padded desc   "))
    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT description FROM expenses WHERE description LIKE '%padded desc%'"
        ).fetchone()
    finally:
        conn.close()
    assert row["description"] == "padded desc"


# ---------- escaping ----------

def test_description_html_escaped_on_profile(client, login):
    login()
    payload = "<script>alert('xss')</script>"
    resp = client.post(URL, data=_valid(description=payload))
    assert resp.status_code == 302
    html = client.get("/profile").get_data(as_text=True)
    assert payload not in html
    assert "&lt;script&gt;" in html


def test_description_html_escaped_on_error_form(client, login):
    login()
    payload = "<script>alert('xss')</script>"
    resp = client.post(URL, data=_valid(amount="0", description=payload))
    html = resp.get_data(as_text=True)
    assert resp.status_code == 400
    assert payload not in html
    assert "&lt;script&gt;" in html


# ---------- placeholders still in place ----------

def test_edit_placeholder_unchanged(client):
    assert "coming in Step 8" in client.get("/expenses/1/edit").get_data(as_text=True)


def test_delete_placeholder_unchanged(client):
    assert "coming in Step 9" in client.get("/expenses/1/delete").get_data(as_text=True)
