"""帳號功能測試。"""
import pytest
from sqlalchemy import select

from models import LoginSession, User

ACCOUNT = {"email": "test@example.com", "password": "password123"}


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_then_me(client):
    res = client.post("/api/auth/register", json=ACCOUNT)
    assert res.status_code == 201
    me = client.get("/api/auth/me", headers=bearer(res.json()["token"]))
    assert me.json() == {"email": "test@example.com"}


def test_password_and_token_are_not_stored_in_plain_text(client, db_factory):
    token = client.post("/api/auth/register", json=ACCOUNT).json()["token"]
    with db_factory() as db:
        assert db.scalar(select(User)).password_hash != ACCOUNT["password"]
        assert db.scalar(select(LoginSession)).token_hash != token


def test_duplicate_email_ignores_case(client):
    client.post("/api/auth/register", json=ACCOUNT)
    res = client.post("/api/auth/register", json={**ACCOUNT, "email": " TEST@example.com "})
    assert res.status_code == 409


@pytest.mark.parametrize("data", [
    {"email": "not-an-email", "password": "password123"},
    {"email": "a@b.com", "password": "short"},
    {"email": "a@b.com", "password": "密" * 25},
])
def test_register_rejects_bad_input(client, data):
    assert client.post("/api/auth/register", json=data).status_code == 422


def test_login(client):
    client.post("/api/auth/register", json=ACCOUNT)
    assert client.post("/api/auth/login", json=ACCOUNT).status_code == 200
    wrong = client.post("/api/auth/login", json={**ACCOUNT, "password": "wrong-password"})
    assert wrong.status_code == 401


def test_me_requires_login(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers=bearer("fake")).status_code == 401


def test_logout_invalidates_token(client):
    token = client.post("/api/auth/register", json=ACCOUNT).json()["token"]
    assert client.post("/api/auth/logout", headers=bearer(token)).status_code == 204
    assert client.get("/api/auth/me", headers=bearer(token)).status_code == 401
