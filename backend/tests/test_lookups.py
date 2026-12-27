import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app import lookups


def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def rdap(days):
    date = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    return httpx.Response(200, json={"events": [{"eventAction": "registration", "eventDate": date}]})


def test_domain_reports_the_youngest_age_and_sends_only_the_domain():
    seen = []

    def handler(request):
        seen.append(str(request.url))
        return rdap(10 if "new.xyz" in request.url.path else 4000)

    result = lookups.domain(["old.com", "new.xyz"], client=client(handler))
    assert (result["outcome"], result["domain"], result["age_days"]) == ("found", "new.xyz", 10)
    assert seen == ["https://rdap.org/domain/old.com", "https://rdap.org/domain/new.xyz"]


def test_domain_follows_the_registry_redirect():
    def handler(request):
        if request.url.host == "rdap.org":
            return httpx.Response(302, headers={"location": "https://registry.example/domain/a.com"})
        return rdap(100)

    assert lookups.domain(["a.com"], client=client(handler))["age_days"] == 100


@pytest.mark.parametrize("response,outcome", [
    (httpx.Response(404), "not_found"),
    (httpx.Response(429), "unavailable"),
    (httpx.Response(200, text="not json"), "unavailable"),
    (httpx.Response(200, json={"events": []}), "unavailable"),
])
def test_domain_failures(response, outcome):
    result = lookups.domain(["a.com"], client=client(lambda _r: response))
    assert result["outcome"] == outcome and result.get("age_days") is None


def test_domain_network_error_is_unavailable():
    def handler(request):
        raise httpx.ConnectTimeout("slow", request=request)

    assert lookups.domain(["a.com"], client=client(handler))["outcome"] == "unavailable"


def test_no_domains_or_links_is_skipped():
    assert lookups.domain([])["outcome"] == "skipped"
    assert lookups.threats([])["outcome"] == "skipped"


def test_threats_without_a_key_is_unavailable_and_sends_nothing(monkeypatch):
    monkeypatch.delenv("SAFE_BROWSING_API_KEY", raising=False)

    def handler(_request):
        raise AssertionError("must not call out")

    assert lookups.threats(["http://a.com"], client=client(handler))["outcome"] == "unavailable"


def test_threats_strips_query_fragment_and_credentials(monkeypatch):
    monkeypatch.setenv("SAFE_BROWSING_API_KEY", "k")
    sent = {}

    def handler(request):
        sent["url"] = str(request.url)
        sent["body"] = json.loads(request.content)
        return httpx.Response(200, json={})

    result = lookups.threats(["https://me:pw@a.com/x?email=me@b.com#frag"], client=client(handler))
    assert result["outcome"] == "not_found"
    assert sent["url"] == "https://safebrowsing.googleapis.com/v4/threatMatches:find?key=k"
    info = sent["body"]["threatInfo"]
    assert info["threatEntries"] == [{"url": "https://a.com/x"}]
    assert "SOCIAL_ENGINEERING" in info["threatTypes"] and sent["body"]["client"]["clientId"]


def test_threats_listed(monkeypatch):
    monkeypatch.setenv("SAFE_BROWSING_API_KEY", "k")
    match = {"matches": [{"threatType": "SOCIAL_ENGINEERING", "threat": {"url": "http://bad.test/"}}]}
    result = lookups.threats(["bad.test/"], client=client(lambda _r: httpx.Response(200, json=match)))
    assert result["outcome"] == "found" and result["listed"] == ["http://bad.test/"]


def test_threats_error_never_leaks_the_key(monkeypatch):
    monkeypatch.setenv("SAFE_BROWSING_API_KEY", "topsecret")
    result = lookups.threats(["http://a.com"], client=client(lambda _r: httpx.Response(403)))
    assert result["outcome"] == "unavailable" and "topsecret" not in str(result)
