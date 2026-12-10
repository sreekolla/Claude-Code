import pytest
from werkzeug.security import generate_password_hash

import app as app_module
from database import db as db_module


@pytest.fixture
def app(tmp_path, monkeypatch):
    """Flask app wired to a throwaway SQLite file seeded with the demo data."""
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    db_module.init_db()
    db_module.seed_db()
    app_module.app.config.update(TESTING=True)
    return app_module.app


@pytest.fixture
def login(client):
    def _login(email="demo@spendly.com", password="demo123"):
        return client.post("/login", data={"email": email, "password": password})

    return _login


@pytest.fixture
def make_user():
    """Insert a user directly (bypasses /register) and return its id."""

    def _make(name="Second User", email="second@example.com", password="password1"):
        conn = db_module.get_db()
        try:
            cur = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password)),
            )
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()

    return _make


@pytest.fixture
def add_expense():
    def _add(user_id, amount, category, date, description=""):
        conn = db_module.get_db()
        try:
            conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) "
                "VALUES (?, ?, ?, ?, ?)",
                (user_id, amount, category, date, description),
            )
            conn.commit()
        finally:
            conn.close()

    return _add
