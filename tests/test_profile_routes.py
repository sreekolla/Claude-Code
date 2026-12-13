import re

from database import db as db_module


def test_unfiltered_profile_matches_seed(client, login):
    login()
    html = client.get("/profile").get_data(as_text=True)
    assert "381.24" in html
    assert re.search(r"profile-stat-value\">8<", html)


def test_range_filter_narrows_page(client, login):
    login()
    month = client.get("/profile/summary").get_json()["recent"][0]["date"][:7]
    html = client.get(f"/profile?from={month}-01&to={month}-05").get_data(as_text=True)
    assert "Showing from" in html
    assert re.search(r"profile-stat-value\">3<", html)  # days 1, 3, 5
    assert "Clear" in html


def test_invalid_date_is_ignored(client, login):
    login()
    resp = client.get("/profile?from=garbage&to=nope")
    assert resp.status_code == 200
    assert re.search(r"profile-stat-value\">8<", resp.get_data(as_text=True))


def test_empty_range_shows_empty_state(client, login):
    login()
    html = client.get("/profile?from=1999-01-01&to=1999-12-31").get_data(as_text=True)
    assert "No expenses in this date range." in html
    assert "0.00" in html


def test_reversed_range_is_swapped(client, login):
    login()
    a = client.get("/profile/summary?from=1999-01-01&to=2999-01-01").get_json()
    b = client.get("/profile/summary?from=2999-01-01&to=1999-01-01").get_json()
    assert a == b
    assert a["count"] == 8


def test_summary_json_matches_page(client, login):
    login()
    resp = client.get("/profile/summary")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["count"] == 8
    assert round(data["total"], 2) == 381.24
    assert set(data) == {"total", "count", "categories", "recent"}
    assert round(sum(c["total"] for c in data["categories"]), 2) == 381.24
    assert len(data["recent"]) == 8
    dates = [r["date"] for r in data["recent"]]
    assert dates == sorted(dates, reverse=True)
    assert set(data["recent"][0]) == {"id", "date", "category", "description", "amount"}


def test_summary_honours_range(client, login):
    login()
    full = client.get("/profile/summary").get_json()
    none = client.get("/profile/summary?from=1999-01-01&to=1999-12-31").get_json()
    assert none["count"] == 0 and none["total"] == 0
    assert none["categories"] == [] and none["recent"] == []
    assert full["count"] == 8


def test_summary_logged_out_is_401(client):
    resp = client.get("/profile/summary")
    assert resp.status_code == 401
    assert resp.get_json() == {"error": "Not logged in"}


def test_deleted_user_session(client, login):
    login()
    conn = db_module.get_db()
    try:
        conn.execute("DELETE FROM expenses")
        conn.execute("DELETE FROM users")
        conn.commit()
    finally:
        conn.close()
    resp = client.get("/profile")
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/login")
    login_again = client.get("/profile/summary")
    assert login_again.status_code == 401


def test_deleted_user_summary_401(client, login):
    login()
    conn = db_module.get_db()
    try:
        conn.execute("DELETE FROM expenses")
        conn.execute("DELETE FROM users")
        conn.commit()
    finally:
        conn.close()
    assert client.get("/profile/summary").status_code == 401


def test_second_user_isolated(client, login, make_user, add_expense):
    uid = make_user()
    add_expense(uid, 7.00, "Food", "2026-12-02", "Mine")
    login("second@example.com", "password1")
    data = client.get("/profile/summary").get_json()
    assert data["count"] == 1 and data["total"] == 7.0
    assert [r["description"] for r in data["recent"]] == ["Mine"]


def test_no_password_hash_in_json(client, login):
    login()
    body = client.get("/profile/summary").get_data(as_text=True)
    assert "password" not in body and "pbkdf2" not in body and "scrypt" not in body


def test_expense_placeholders_unchanged(client):
    assert b"coming in Step 7" in client.get("/expenses/add").data
    assert b"coming in Step 8" in client.get("/expenses/1/edit").data
    assert b"coming in Step 9" in client.get("/expenses/1/delete").data
