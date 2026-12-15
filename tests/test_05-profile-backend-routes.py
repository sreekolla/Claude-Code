"""Tests for Step 5 - profile backend routes (spec 05-profile-backend-routes.md)."""
import re
from datetime import date

import pytest

from database import db as db_module

DEMO_EMAIL = "demo@spendly.com"


def day(n):
    return date.today().replace(day=n).isoformat()


@pytest.fixture
def demo_id():
    conn = db_module.get_db()
    try:
        return conn.execute(
            "SELECT id FROM users WHERE email = ?", (DEMO_EMAIL,)
        ).fetchone()["id"]
    finally:
        conn.close()


@pytest.fixture
def logged_in(client, login):
    login()
    return client


def summary(client, **params):
    return client.get("/profile/summary", query_string=params)


# ------------------------------------------------------------------ #
# Auth guards                                                         #
# ------------------------------------------------------------------ #

def test_profile_logged_out_redirects_to_login_without_next(client):
    resp = client.get("/profile")
    assert resp.status_code == 302
    location = resp.headers["Location"]
    assert location.endswith("/login")
    assert "next" not in location


def test_summary_logged_out_returns_401_json(client):
    resp = client.get("/profile/summary")
    assert resp.status_code == 401
    assert resp.is_json
    assert resp.get_json() == {"error": "Not logged in"}


def test_summary_logged_out_does_not_redirect(client):
    resp = client.get("/profile/summary")
    assert "Location" not in resp.headers


# ------------------------------------------------------------------ #
# /profile happy path and filtering                                   #
# ------------------------------------------------------------------ #

def test_profile_no_params_shows_all_time_demo_data(logged_in):
    resp = logged_in.get("/profile")
    assert resp.status_code == 200
    assert b"381.24" in resp.data


def test_profile_range_shows_only_inclusive_range(logged_in):
    resp = logged_in.get("/profile", query_string={"from": day(5), "to": day(12)})
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "250.00" in html  # 120 + 60 + 45 + 25
    # Out-of-range expenses absent
    assert "Lunch at cafe" not in html  # day 1
    assert "Metro card top-up" not in html  # day 3
    assert "New shoes" not in html  # day 15
    assert "Miscellaneous" not in html  # day 18
    # Boundary-inclusive items present
    assert "Electricity bill" in html  # day 5
    assert "Movie tickets" in html  # day 12


def test_profile_invalid_from_is_ignored(logged_in):
    resp = logged_in.get("/profile", query_string={"from": "garbage"})
    assert resp.status_code == 200
    assert b"381.24" in resp.data


def test_profile_invalid_to_is_ignored(logged_in):
    resp = logged_in.get("/profile", query_string={"to": "2026-13-45"})
    assert resp.status_code == 200
    assert b"381.24" in resp.data


def test_profile_empty_params_are_ignored(logged_in):
    resp = logged_in.get("/profile?from=&to=")
    assert resp.status_code == 200
    assert b"381.24" in resp.data


def test_profile_empty_range_shows_zero_and_empty_message(logged_in):
    resp = logged_in.get(
        "/profile", query_string={"from": "2000-01-01", "to": "2000-01-31"}
    )
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "381.24" not in html
    assert re.search(r"no (expenses|transactions)|nothing|empty", html, re.I)


def test_profile_filter_form_retains_values_and_has_clear(logged_in):
    resp = logged_in.get("/profile", query_string={"from": day(5), "to": day(12)})
    html = resp.get_data(as_text=True)
    assert "<form" in html
    assert 'method="get"' in html.lower()
    assert day(5) in html and day(12) in html
    assert f'value="{day(5)}"' in html
    assert f'value="{day(12)}"' in html
    assert re.search(r'href="/profile"', html)


def test_profile_from_after_to_does_not_error_and_matches_summary(logged_in):
    params = {"from": day(12), "to": day(5)}
    page = logged_in.get("/profile", query_string=params)
    js = summary(logged_in, **params)
    assert page.status_code == 200
    assert js.status_code == 200
    data = js.get_json()
    # Either swapped (250.0) or ignored (381.24); must be one of them.
    assert data["total"] in (pytest.approx(250.0), pytest.approx(381.24))
    expected = "250.00" if data["total"] == pytest.approx(250.0) else "381.24"
    assert expected in page.get_data(as_text=True)


def test_profile_single_day_range_inclusive(logged_in):
    data = summary(logged_in, **{"from": day(9), "to": day(9)}).get_json()
    assert data["count"] == 1
    assert data["total"] == pytest.approx(45.0)


# ------------------------------------------------------------------ #
# /profile/summary JSON                                               #
# ------------------------------------------------------------------ #

def test_summary_shape_and_types(logged_in):
    resp = summary(logged_in)
    assert resp.status_code == 200
    assert resp.is_json
    data = resp.get_json()
    assert set(data.keys()) >= {"total", "count", "categories", "recent"}
    assert isinstance(data["total"], (int, float))
    assert isinstance(data["count"], int)
    assert isinstance(data["categories"], list)
    assert isinstance(data["recent"], list)
    for c in data["categories"]:
        assert set(c.keys()) >= {"category", "total", "count", "pct"}
        assert isinstance(c["category"], str)
        assert isinstance(c["total"], (int, float))
        assert isinstance(c["count"], int)
        assert isinstance(c["pct"], (int, float))
    for r in data["recent"]:
        assert set(r.keys()) >= {"id", "date", "category", "description", "amount"}
        assert isinstance(r["id"], int)
        assert isinstance(r["amount"], (int, float))
        assert not isinstance(r["amount"], str)


def test_summary_all_time_values(logged_in):
    data = summary(logged_in).get_json()
    assert data["total"] == pytest.approx(381.24)
    assert data["count"] == 8
    assert len(data["recent"]) == 8
    assert len(data["categories"]) == 7


def test_summary_categories_ordered_by_total_desc_and_pct_sums_to_100(logged_in):
    cats = summary(logged_in).get_json()["categories"]
    totals = [c["total"] for c in cats]
    assert totals == sorted(totals, reverse=True)
    assert cats[0]["category"] == "Bills"
    assert sum(c["pct"] for c in cats) == pytest.approx(100, abs=1.0)


def test_summary_recent_newest_first(logged_in):
    recent = summary(logged_in).get_json()["recent"]
    dates = [r["date"] for r in recent]
    assert dates == sorted(dates, reverse=True)
    assert recent[0]["description"] == "Miscellaneous"


def test_summary_honours_from_to(logged_in):
    data = summary(logged_in, **{"from": day(5), "to": day(12)}).get_json()
    assert data["count"] == 4
    assert data["total"] == pytest.approx(250.0)
    assert {c["category"] for c in data["categories"]} == {
        "Bills", "Health", "Food", "Entertainment",
    }
    assert all(day(5) <= r["date"] <= day(12) for r in data["recent"])


def test_summary_from_only(logged_in):
    data = summary(logged_in, **{"from": day(15)}).get_json()
    assert data["count"] == 2
    assert data["total"] == pytest.approx(99.99)


def test_summary_to_only(logged_in):
    data = summary(logged_in, to=day(3)).get_json()
    assert data["count"] == 2
    assert data["total"] == pytest.approx(31.25)


@pytest.mark.parametrize("params", [
    {"from": "garbage"},
    {"to": "not-a-date"},
    {"from": "", "to": ""},
    {"from": "2026-02-30"},
    {"from": "05/12/2026"},
])
def test_summary_invalid_dates_ignored(logged_in, params):
    resp = summary(logged_in, **params)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["count"] == 8
    assert data["total"] == pytest.approx(381.24)


def test_summary_empty_range_zero_totals(logged_in):
    data = summary(logged_in, **{"from": "2000-01-01", "to": "2000-01-31"}).get_json()
    assert data["total"] == 0
    assert data["count"] == 0
    assert data["categories"] == []
    assert data["recent"] == []


def test_summary_from_after_to_consistent_with_profile_rule(logged_in):
    swapped = summary(logged_in, **{"from": day(5), "to": day(12)}).get_json()
    reversed_ = summary(logged_in, **{"from": day(12), "to": day(5)}).get_json()
    all_time = summary(logged_in).get_json()
    assert reversed_["total"] in (
        pytest.approx(swapped["total"]), pytest.approx(all_time["total"])
    )


def test_summary_matches_profile_html(logged_in):
    data = summary(logged_in).get_json()
    html = logged_in.get("/profile").get_data(as_text=True)
    assert f"{data['total']:.2f}" in html
    for r in data["recent"]:
        assert r["description"] in html


# ------------------------------------------------------------------ #
# Isolation                                                           #
# ------------------------------------------------------------------ #

def test_second_user_sees_only_own_data(client, login, make_user, add_expense):
    uid = make_user(email="other@example.com", password="password1")
    add_expense(uid, 7.5, "Food", day(2), "Other user snack")
    login(email="other@example.com", password="password1")

    data = summary(client).get_json()
    assert data["count"] == 1
    assert data["total"] == pytest.approx(7.5)
    assert [r["description"] for r in data["recent"]] == ["Other user snack"]

    html = client.get("/profile").get_data(as_text=True)
    assert "Other user snack" in html
    assert "Electricity bill" not in html
    assert "381.24" not in html


def test_second_user_with_no_expenses_gets_zero(client, login, make_user):
    make_user(email="empty@example.com", password="password1")
    login(email="empty@example.com", password="password1")
    data = summary(client).get_json()
    assert data["total"] == 0 and data["count"] == 0
    html = client.get("/profile").get_data(as_text=True)
    assert "Electricity bill" not in html


def test_demo_user_does_not_see_other_users_expenses(
    logged_in, make_user, add_expense
):
    uid = make_user(email="other@example.com")
    add_expense(uid, 999.0, "Other", day(4), "Secret purchase")
    data = summary(logged_in).get_json()
    assert data["count"] == 8
    assert data["total"] == pytest.approx(381.24)
    assert "Secret purchase" not in logged_in.get("/profile").get_data(as_text=True)


# ------------------------------------------------------------------ #
# Deleted user session                                                #
# ------------------------------------------------------------------ #

def _delete_demo(demo_id):
    conn = db_module.get_db()
    try:
        conn.execute("DELETE FROM expenses WHERE user_id = ?", (demo_id,))
        conn.execute("DELETE FROM users WHERE id = ?", (demo_id,))
        conn.commit()
    finally:
        conn.close()


def test_profile_deleted_user_redirects_and_clears_session(logged_in, demo_id):
    _delete_demo(demo_id)
    resp = logged_in.get("/profile")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")
    with logged_in.session_transaction() as sess:
        assert "user_id" not in sess


def test_summary_deleted_user_returns_401_and_clears_session(logged_in, demo_id):
    _delete_demo(demo_id)
    resp = logged_in.get("/profile/summary")
    assert resp.status_code == 401
    assert resp.get_json() == {"error": "Not logged in"}
    with logged_in.session_transaction() as sess:
        assert "user_id" not in sess


# ------------------------------------------------------------------ #
# No password hash leakage                                            #
# ------------------------------------------------------------------ #

def _hash():
    conn = db_module.get_db()
    try:
        return conn.execute(
            "SELECT password_hash FROM users WHERE email = ?", (DEMO_EMAIL,)
        ).fetchone()["password_hash"]
    finally:
        conn.close()


@pytest.mark.parametrize("path", [
    "/profile",
    "/profile/summary",
    "/profile?from=2000-01-01&to=2000-01-02",
])
def test_no_password_hash_in_responses(logged_in, path):
    h = _hash()
    resp = logged_in.get(path)
    body = resp.get_data(as_text=True)
    assert h not in body
    assert "password_hash" not in body
    assert "pbkdf2:" not in body and "scrypt:" not in body


# ------------------------------------------------------------------ #
# Placeholders unchanged                                              #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("path,marker", [
    ("/expenses/add", "Step 7"),
    ("/expenses/1/edit", "Step 8"),
    ("/expenses/1/delete", "Step 9"),
])
def test_expense_placeholders_keep_step_markers(logged_in, path, marker):
    resp = logged_in.get(path)
    assert resp.status_code == 200
    assert f"coming in {marker}" in resp.get_data(as_text=True)


# ------------------------------------------------------------------ #
# DB helpers                                                          #
# ------------------------------------------------------------------ #

def test_get_user_returns_public_fields_only(app, demo_id):
    user = db_module.get_user(demo_id)
    assert user is not None
    keys = set(user.keys())
    assert keys == {"id", "name", "email", "created_at"}
    assert user["email"] == DEMO_EMAIL
    assert user["name"] == "Demo User"
    assert "password_hash" not in keys


def test_get_user_unknown_id_returns_none(app):
    assert db_module.get_user(99999) is None


def test_get_expense_stats_all_time(app, demo_id):
    s = db_module.get_expense_stats(demo_id)
    assert s["total"] == pytest.approx(381.24)
    assert s["count"] == 8


def test_get_expense_stats_range_inclusive(app, demo_id):
    s = db_module.get_expense_stats(demo_id, day(5), day(12))
    assert s["total"] == pytest.approx(250.0)
    assert s["count"] == 4


def test_get_expense_stats_only_from_or_only_to(app, demo_id):
    assert db_module.get_expense_stats(demo_id, date_from=day(15))["count"] == 2
    assert db_module.get_expense_stats(demo_id, date_to=day(3))["count"] == 2


def test_get_expense_stats_no_expenses_total_zero(app, make_user):
    uid = make_user()
    s = db_module.get_expense_stats(uid)
    assert s["total"] == 0
    assert s["count"] == 0


def test_get_expense_stats_empty_range_total_zero(app, demo_id):
    s = db_module.get_expense_stats(demo_id, "2000-01-01", "2000-01-02")
    assert s["total"] == 0
    assert s["count"] == 0


def test_get_expense_stats_scoped_to_user(app, demo_id, make_user, add_expense):
    uid = make_user()
    add_expense(uid, 5.0, "Food", day(1))
    assert db_module.get_expense_stats(uid)["total"] == pytest.approx(5.0)
    assert db_module.get_expense_stats(demo_id)["total"] == pytest.approx(381.24)


def test_get_category_breakdown_grouped_and_ordered(app, demo_id, add_expense):
    # Add a second Food row so grouping is exercised
    add_expense(demo_id, 1.0, "Food", day(20))
    rows = db_module.get_category_breakdown(demo_id)
    by_cat = {r["category"]: r for r in rows}
    assert len(rows) == 7
    assert by_cat["Food"]["total"] == pytest.approx(58.5)
    assert by_cat["Food"]["count"] == 3
    totals = [r["total"] for r in rows]
    assert totals == sorted(totals, reverse=True)
    assert rows[0]["category"] == "Bills"


def test_get_category_breakdown_range(app, demo_id):
    rows = db_module.get_category_breakdown(demo_id, day(5), day(12))
    assert [r["category"] for r in rows] == ["Bills", "Health", "Food", "Entertainment"]
    assert sum(r["total"] for r in rows) == pytest.approx(250.0)


def test_get_category_breakdown_empty(app, demo_id):
    assert list(db_module.get_category_breakdown(demo_id, "2000-01-01", "2000-01-02")) == []


def test_get_category_breakdown_scoped_to_user(app, make_user, add_expense):
    uid = make_user()
    add_expense(uid, 3.0, "Other", day(1))
    rows = db_module.get_category_breakdown(uid)
    assert [r["category"] for r in rows] == ["Other"]


def test_get_recent_expenses_newest_first_default_limit(app, demo_id):
    rows = db_module.get_recent_expenses(demo_id)
    assert len(rows) == 8
    assert [r["date"] for r in rows] == sorted((r["date"] for r in rows), reverse=True)
    assert set(rows[0].keys()) >= {"id", "date", "category", "description", "amount"}
    assert "password_hash" not in rows[0].keys()


def test_get_recent_expenses_limit(app, demo_id):
    rows = db_module.get_recent_expenses(demo_id, limit=3)
    assert len(rows) == 3
    assert [r["description"] for r in rows] == [
        "Miscellaneous", "New shoes", "Movie tickets",
    ]


def test_get_recent_expenses_default_limit_is_10(app, demo_id, add_expense):
    for i in range(5):
        add_expense(demo_id, 1.0, "Other", day(19), f"extra {i}")
    assert len(db_module.get_recent_expenses(demo_id)) == 10


def test_get_recent_expenses_tie_broken_by_id_desc(app, demo_id, add_expense):
    add_expense(demo_id, 1.0, "Other", day(28), "first")
    add_expense(demo_id, 2.0, "Other", day(28), "second")
    rows = db_module.get_recent_expenses(demo_id, limit=2)
    assert [r["description"] for r in rows] == ["second", "first"]
    assert rows[0]["id"] > rows[1]["id"]


def test_get_recent_expenses_range(app, demo_id):
    rows = db_module.get_recent_expenses(demo_id, day(5), day(12))
    assert [r["description"] for r in rows] == [
        "Movie tickets", "Groceries", "Pharmacy", "Electricity bill",
    ]


def test_get_recent_expenses_scoped_to_user(app, demo_id, make_user, add_expense):
    uid = make_user()
    add_expense(uid, 3.0, "Other", day(1), "mine")
    rows = db_module.get_recent_expenses(uid)
    assert [r["description"] for r in rows] == ["mine"]


def test_helpers_treat_sql_injection_dates_as_data(app, demo_id):
    s = db_module.get_expense_stats(demo_id, "2000-01-01' OR '1'='1", None)
    # Bound parameter: string compare only, must not bypass user scoping or error
    assert s["count"] <= 8
