"""Rate limits must key on the real client, even behind the Next.js proxy."""

from unittest.mock import patch

import pytest
from starlette.requests import Request

from app.api.deps import client_ip
from app.core.config import Settings

SETTINGS = Settings(trusted_proxies=["127.0.0.1/32", "172.16.0.0/12"])


def _request(peer: str, forwarded: str | None = None) -> Request:
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded else []
    return Request({"type": "http", "client": (peer, 5000), "headers": headers})


@pytest.mark.parametrize(
    ("peer", "forwarded", "expected"),
    [
        ("203.0.113.9", None, "203.0.113.9"),  # direct client
        ("203.0.113.9", "10.0.0.1", "203.0.113.9"),  # untrusted peer can't claim another IP
        ("127.0.0.1", "10.0.0.1", "10.0.0.1"),  # via trusted proxy
        ("172.18.0.5", "10.0.0.1", "10.0.0.1"),  # trusted proxy matched by CIDR
        ("127.0.0.1", "1.2.3.4, 10.0.0.1", "10.0.0.1"),  # spoofed leading hop is ignored
        ("127.0.0.1", "10.0.0.1, 172.18.0.5", "10.0.0.1"),  # skips our own proxy hops
        ("127.0.0.1", None, "127.0.0.1"),
    ],
)
def test_client_ip(peer, forwarded, expected):
    assert client_ip(_request(peer, forwarded), SETTINGS) == expected


def test_login_rate_limit_is_per_forwarded_client(client):
    def attempt(i: int, ip: str):
        payload = {"email": f"user{i}@example.com", "password": "wrong-pass"}
        return client.post("/auth/login", json=payload, headers={"X-Forwarded-For": ip})

    # TestClient's peer is "testclient"; treat it as our trusted proxy.
    with patch("app.api.deps._is_trusted", lambda ip, _: ip == "testclient"):
        for i in range(10):
            attempt(i, "10.0.0.1")
        blocked = attempt(10, "10.0.0.1")
        other = attempt(11, "10.0.0.2")
    assert blocked.status_code == 429
    assert other.status_code == 401


def test_login_attempts_are_limited_per_account_regardless_of_ip(client):
    payload = {"email": "victim@example.com", "password": "wrong-pass"}
    with patch("app.api.deps._is_trusted", lambda ip, _: ip == "testclient"):
        statuses = [
            client.post(
                "/auth/login", json=payload, headers={"X-Forwarded-For": f"10.0.0.{i}"}
            ).status_code
            for i in range(11)
        ]
    assert statuses[:10] == [401] * 10
    assert statuses[10] == 429
