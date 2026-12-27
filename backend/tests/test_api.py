import pytest
from fastapi.testclient import TestClient

from app import classifier, main


@pytest.fixture
def client():
    main.hits.clear()
    return TestClient(main.app)


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_check_returns_the_agreed_shape(client):
    body = client.post("/api/check", json={"text": "Pay Rs 1,300 registration fee to a@ybl"}).json()
    assert body["level"] == "high"
    assert set(body) == {"score", "level", "signs", "lookups", "next_steps"}
    assert set(body["lookups"]) == {"company", "domain", "threats", "classifier"}


@pytest.mark.parametrize("payload", [{}, {"text": ""}, {"text": "   "}, {"text": "x" * 10001},
                                     {"text": "hi", "company": "c" * 201}])
def test_bad_input_is_422_without_echoing_it(client, payload):
    response = client.post("/api/check", json=payload)
    assert response.status_code == 422
    assert "xxxx" not in response.text


def test_lone_surrogate_does_not_crash(client):
    response = client.post("/api/check", content=b'{"text": "pay the fee \\ud800"}',
                           headers={"content-type": "application/json"})
    assert response.status_code in (200, 422)


def test_huge_body_is_rejected(client):
    assert client.post("/api/check", json={"text": "x" * 200_000}).status_code == 413


def test_rate_limit_is_per_ip(client, monkeypatch):
    monkeypatch.setattr(main, "RATE_LIMIT", 2)
    monkeypatch.setattr(main, "TRUST_PROXY", True)
    post = lambda ip: client.post("/api/check", json={"text": "hi"},
                                  headers={"x-forwarded-for": ip}).status_code
    assert [post("1.1.1.1") for _ in range(3)] == [200, 200, 429]
    assert post("2.2.2.2") == 200
    # A client-supplied entry cannot dodge the limit: only the proxy's last entry counts.
    assert post("9.9.9.9, 1.1.1.1") == 429


def test_forwarded_header_ignored_unless_trusted(client, monkeypatch):
    monkeypatch.setattr(main, "RATE_LIMIT", 1)
    monkeypatch.setattr(main, "TRUST_PROXY", False)
    post = lambda ip: client.post("/api/check", json={"text": "hi"},
                                  headers={"x-forwarded-for": ip}).status_code
    assert [post("1.1.1.1"), post("2.2.2.2")] == [200, 429]


def test_global_cap_holds_when_forwarded_ips_are_spoofed(client, monkeypatch):
    monkeypatch.setattr(main, "GLOBAL_LIMIT", 3)
    monkeypatch.setattr(main, "TRUST_PROXY", True)
    codes = [client.post("/api/check", json={"text": "hi"},
                         headers={"x-forwarded-for": f"10.0.0.{i}"}).status_code for i in range(5)]
    assert codes == [200, 200, 200, 429, 429]


def test_model_is_loaded_at_startup_not_on_the_first_request():
    # The first load takes longer than the proxy's 30 s timeout on a slow disk.
    classifier._model.cache_clear()
    with TestClient(main.app):
        assert classifier._model.cache_info().currsize == 1
