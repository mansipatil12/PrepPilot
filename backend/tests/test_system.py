def test_health_reports_database_ok(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "database": "ok"}
    assert res.headers["x-request-id"]


def test_request_id_is_echoed(client):
    res = client.get("/health", headers={"X-Request-ID": "abc123"})
    assert res.headers["x-request-id"] == "abc123"


def test_unknown_route_uses_error_envelope(client):
    res = client.get("/does-not-exist")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"


def test_validation_errors_use_error_envelope(client):
    res = client.post("/auth/register", json={"email": "not-an-email"})
    assert res.status_code == 422
    body = res.json()["error"]
    assert body["code"] == "validation_error"
    assert {tuple(d["loc"]) for d in body["details"]} >= {
        ("body", "email"),
        ("body", "password"),
        ("body", "display_name"),
    }


def test_cors_allows_configured_origin_only(client):
    allowed = client.options(
        "/health",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"},
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"

    blocked = client.options(
        "/health",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in blocked.headers


def test_provider_status_reports_mocks(client):
    res = client.get("/providers/status")
    assert res.status_code == 200
    by_kind = {s["kind"]: s for s in res.json()}
    assert by_kind["llm"]["is_mock"] is True
    assert by_kind["video_search"]["is_mock"] is True
    assert by_kind["questions"]["active"] == "seeded-questions"
