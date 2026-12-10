import re


def test_logged_out_redirects_to_login(client):
    resp = client.get("/profile")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")


def test_demo_login_lands_on_real_profile(client, login):
    resp = login()
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/profile")

    page = client.get("/profile")
    assert page.status_code == 200
    assert b"coming in Step 4" not in page.data


def test_shows_account_details(client, login):
    login()
    html = client.get("/profile").get_data(as_text=True)
    assert "Demo User" in html
    assert "demo@spendly.com" in html
    assert "Member since" in html


def test_never_shows_password_hash(client, login):
    login()
    html = client.get("/profile").get_data(as_text=True)
    assert "password_hash" not in html
    assert "pbkdf2" not in html
    assert "scrypt" not in html


def test_totals_match_seed_data(client, login):
    login()
    html = client.get("/profile").get_data(as_text=True)
    assert "381.24" in html
    assert re.search(r"profile-stat-value\">8<", html)


def test_category_breakdown_sums_to_total(client, login):
    login()
    html = client.get("/profile").get_data(as_text=True)
    amounts = re.findall(r'profile-cat-amount">([\d.]+)<', html)
    assert len(amounts) == 7
    assert round(sum(float(a) for a in amounts), 2) == 381.24
    for category in ("Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other"):
        assert category in html


def test_recent_expenses_limited_to_ten_newest_first(client, login, add_expense):
    from database.db import get_db

    conn = get_db()
    try:
        demo_id = conn.execute(
            "SELECT id FROM users WHERE email = ?", ("demo@spendly.com",)
        ).fetchone()["id"]
    finally:
        conn.close()
    for i in range(1, 13):
        add_expense(demo_id, 1.00, "Other", f"2099-01-{i:02d}", f"extra-{i:02d}")

    login()
    html = client.get("/profile").get_data(as_text=True)
    rows = re.findall(r"<tr>\s*<td>(\d{4}-\d{2}-\d{2})</td>", html)
    assert len(rows) == 10
    assert rows == sorted(rows, reverse=True)
    assert "extra-12" in html
    assert "extra-03" in html
    assert "extra-02" not in html


def test_new_user_without_expenses_sees_empty_state(client, login, make_user):
    make_user()
    login("second@example.com", "password1")
    resp = client.get("/profile")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "0.00" in html
    assert "No expenses yet" in html
    assert "No spending to break down yet" in html


def test_users_only_see_their_own_expenses(client, login, make_user, add_expense):
    other = make_user()
    add_expense(other, 7.77, "Food", "2026-01-01", "only-for-second-user")

    login()
    demo_html = client.get("/profile").get_data(as_text=True)
    assert "only-for-second-user" not in demo_html
    assert "7.77" not in demo_html

    client.get("/logout")
    login("second@example.com", "password1")
    html = client.get("/profile").get_data(as_text=True)
    assert "only-for-second-user" in html
    assert "Groceries" not in html
    assert "381.24" not in html


def test_session_for_deleted_user_is_cleared(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 99999
    resp = client.get("/profile")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")
    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_navbar_links_depend_on_login_state(client, login):
    logged_out = client.get("/").get_data(as_text=True)
    assert ">Profile<" not in logged_out
    assert ">Sign out<" not in logged_out

    login()
    logged_in = client.get("/profile").get_data(as_text=True)
    assert ">Profile<" in logged_in
    assert ">Sign out<" in logged_in


def test_expense_placeholders_untouched(client):
    assert b"coming in Step 7" in client.get("/expenses/add").data
    assert b"coming in Step 8" in client.get("/expenses/1/edit").data
    assert b"coming in Step 9" in client.get("/expenses/1/delete").data
