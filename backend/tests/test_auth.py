from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import User, UserSession
from tests.conftest import register


def test_register_sets_httponly_cookie_and_returns_user(client):
    res = client.post(
        "/auth/register",
        json={"email": "Asha@Example.com", "password": "correct-horse-1", "display_name": " Asha "},
    )
    assert res.status_code == 201
    body = res.json()
    assert body["user"]["email"] == "asha@example.com"
    assert body["user"]["display_name"] == "Asha"
    assert "token" not in body
    cookie = res.headers["set-cookie"]
    assert "aso_session=" in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie


def test_password_is_hashed_and_session_token_not_stored_in_plaintext(client):
    register(client, "asha@example.com", password="correct-horse-1")
    token = client.cookies.get("aso_session")
    with SessionLocal() as db:
        user = db.scalar(select(User))
        session = db.scalar(select(UserSession))
    assert user.password_hash.startswith("$argon2")
    assert "correct-horse-1" not in user.password_hash
    assert session.token_hash != token


def test_duplicate_email_is_rejected_case_insensitively(client, make_client):
    register(client, "asha@example.com")
    res = make_client().post(
        "/auth/register",
        json={"email": "ASHA@example.com", "password": "another-pass-1", "display_name": "A"},
    )
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "email_taken"


def test_short_password_is_rejected(client):
    res = client.post(
        "/auth/register", json={"email": "a@example.com", "password": "short", "display_name": "A"}
    )
    assert res.status_code == 422


def test_login_me_logout_flow(client, make_client):
    register(client, "asha@example.com", password="correct-horse-1")

    browser = make_client()
    assert browser.get("/auth/me").status_code == 401

    res = browser.post(
        "/auth/login", json={"email": "asha@example.com", "password": "correct-horse-1"}
    )
    assert res.status_code == 200
    assert browser.get("/auth/me").json()["email"] == "asha@example.com"

    assert browser.post("/auth/logout").status_code == 204
    assert browser.get("/auth/me").status_code == 401


def test_logged_out_token_cannot_be_replayed(client, make_client):
    register(client, "asha@example.com")
    token = client.cookies.get("aso_session")
    client.post("/auth/logout")

    attacker = make_client()
    attacker.cookies.set("aso_session", token)
    assert attacker.get("/auth/me").status_code == 401


def test_wrong_password_and_unknown_email_give_same_error(client, make_client):
    register(client, "asha@example.com")
    other = make_client()
    wrong = other.post("/auth/login", json={"email": "asha@example.com", "password": "nope-nope"})
    unknown = other.post("/auth/login", json={"email": "who@example.com", "password": "nope-nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_login_is_rate_limited(client):
    payload = {"email": "who@example.com", "password": "wrong-pass"}
    statuses = [client.post("/auth/login", json=payload).status_code for _ in range(11)]
    assert statuses[:10] == [401] * 10
    assert statuses[10] == 429
    last = client.post("/auth/login", json=payload)
    assert last.json()["error"]["code"] == "rate_limited"
    assert int(last.headers["retry-after"]) > 0


def test_list_sessions_marks_current(client):
    register(client, "asha@example.com")
    client.post("/auth/login", json={"email": "asha@example.com", "password": "correct-horse-1"})
    sessions = client.get("/auth/sessions").json()
    assert len(sessions) == 2
    assert [s["current"] for s in sessions].count(True) == 1
