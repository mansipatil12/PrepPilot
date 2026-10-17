"""Student-owned records must be invisible to other users (SPEC §12, §15, §29)."""

import uuid

import pytest

from app.api.deps import get_owned_or_404
from app.core.errors import AppError
from app.db.session import SessionLocal
from app.models import User, UserSession
from tests.conftest import register


def test_user_cannot_revoke_another_users_session(make_client):
    alice, bob = make_client(), make_client()
    register(alice, "alice@example.com")
    register(bob, "bob@example.com")
    bob_session_id = bob.get("/auth/sessions").json()[0]["id"]

    res = alice.delete(f"/auth/sessions/{bob_session_id}")

    assert res.status_code == 404  # Not 403: don't reveal that the record exists.
    assert bob.get("/auth/me").status_code == 200


def test_user_can_revoke_own_other_session(make_client):
    laptop, phone = make_client(), make_client()
    register(laptop, "alice@example.com")
    phone.post("/auth/login", json={"email": "alice@example.com", "password": "correct-horse-1"})
    phone_session = next(s for s in phone.get("/auth/sessions").json() if s["current"])

    assert laptop.delete(f"/auth/sessions/{phone_session['id']}").status_code == 204
    assert phone.get("/auth/me").status_code == 401
    assert laptop.get("/auth/me").status_code == 200


def test_user_sessions_list_excludes_other_users(make_client):
    alice, bob = make_client(), make_client()
    register(alice, "alice@example.com")
    register(bob, "bob@example.com")
    assert len(alice.get("/auth/sessions").json()) == 1


def test_get_owned_or_404_helper(make_client):
    alice, bob = make_client(), make_client()
    register(alice, "alice@example.com")
    register(bob, "bob@example.com")
    with SessionLocal() as db:
        users = {u.email: u for u in db.query(User).all()}
        bob_session = db.query(UserSession).filter_by(user_id=users["bob@example.com"].id).one()

        assert (
            get_owned_or_404(db, UserSession, bob_session.id, users["bob@example.com"]) is not None
        )
        with pytest.raises(AppError) as exc:
            get_owned_or_404(db, UserSession, bob_session.id, users["alice@example.com"])
        assert exc.value.status_code == 404
        with pytest.raises(AppError):
            get_owned_or_404(db, UserSession, uuid.uuid4(), users["bob@example.com"])
