"""Outside lookups. Each returns {"outcome": found|not_found|unavailable|skipped, "detail": str, ...}."""
import logging
import os
import re
from datetime import datetime, timezone

import httpx

from app.extract import split_url

# httpx logs full request URLs at INFO, and the Safe Browsing key is in the query string.
logging.getLogger("httpx").setLevel(logging.WARNING)



_SUFFIX = re.compile(r"(?: (?:private|pvt|limited|ltd|llp|opc))+$")


def normalise(name: str) -> str:
    words = " ".join(re.sub(r"[^a-z0-9]+", " ", name.lower().replace("&", " and ")).split())
    return _SUFFIX.sub("", words)


def _connect():
    import psycopg

    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3)


def _result(outcome: str, detail: str, **extra) -> dict:
    return {"outcome": outcome, "detail": detail, **extra}


def company(name: str | None, connect=None) -> dict:
    if not name or not normalise(name):
        return _result("skipped", "No company name found. Type it in the company box.", matches=[])
    if connect is None and not os.getenv("DATABASE_URL"):
        return _result("unavailable", "Company register is not set up on this server.", matches=[])
    with (connect or _connect)() as db:
        if not db.execute("SELECT EXISTS (SELECT 1 FROM companies)").fetchone()[0]:
            return _result("unavailable", "No company data has been loaded.", matches=[])
        rows = db.execute("SELECT name, cin, status FROM companies WHERE name_norm = %s LIMIT 5",
                          (normalise(name),)).fetchall()
    if not rows:
        return _result("not_found", f"No exact match for '{name}' in the loaded data. The registered "
                       "name can differ from the brand name.", matches=[])
    matches = [{"name": n, "cin": c, "status": s} for n, c, s in rows]
    listed = "; ".join(f"{m['name']} ({m['status']})" for m in matches)
    return _result("found", f"Registered: {listed}. Scammers also copy real company names.", matches=matches)


RDAP = "https://rdap.org/domain/"
SAFE_BROWSING = "https://safebrowsing.googleapis.com/v4/threatMatches:find"


def _client() -> httpx.Client:
    return httpx.Client(timeout=5)


def _age_days(client: httpx.Client, name: str) -> int | None:
    """Days since registration; None when there is no record. Raises when we could not tell."""
    # `name` is a validated hostname (extract.registrable), so it cannot change the host or path.
    response = client.get(RDAP + name, follow_redirects=True)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    date = next(e["eventDate"] for e in response.json()["events"] if e["eventAction"] == "registration")
    registered = datetime.fromisoformat(date)
    if registered.tzinfo is None:
        registered = registered.replace(tzinfo=timezone.utc)
    return max(0, (datetime.now(timezone.utc) - registered).days)


def domain(names: list[str], client: httpx.Client | None = None) -> dict:
    if not names:
        return _result("skipped", "No website of its own to check.")
    ages, failed = {}, False
    with client or _client() as http:
        for name in names[:3]:
            try:
                age = _age_days(http, name)
            except Exception:  # timeout, bad status, unexpected body
                failed = True
                continue
            if age is not None:
                ages[name] = age
    if ages:
        name = min(ages, key=ages.get)
        return _result("found", f"{name} was registered {ages[name]} days ago. An old domain does not "
                       "make an offer genuine.", domain=name, age_days=ages[name])
    if failed:
        return _result("unavailable", "The domain registry did not answer.")
    return _result("not_found", "No registration record. Some domain endings do not publish one.")


def _bare(link: str) -> str | None:
    """Drop credentials, query and fragment before a link leaves this server."""
    parts = split_url(link)
    return f"{parts[0]}://{parts[1]}{parts[2]}" if parts else None


def threats(links: list[str], client: httpx.Client | None = None) -> dict:
    entries = list(dict.fromkeys(filter(None, map(_bare, links))))[:50]
    if not entries:
        return _result("skipped", "No links to check.")
    key = os.getenv("SAFE_BROWSING_API_KEY")
    if not key:
        return _result("unavailable", "Unsafe-site check is not set up on this server.")
    body = {
        "client": {"clientId": "internship-check", "clientVersion": "0.1"},
        "threatInfo": {
            "threatTypes": ["MALWARE", "SOCIAL_ENGINEERING", "UNWANTED_SOFTWARE"],
            "platformTypes": ["ANY_PLATFORM"],
            "threatEntryTypes": ["URL"],
            "threatEntries": [{"url": u} for u in entries],
        },
    }
    with client or _client() as http:
        response = http.post(SAFE_BROWSING, params={"key": key}, json=body)
    if response.status_code != 200:
        return _result("unavailable", "Google Safe Browsing did not answer.")
    listed = [m["threat"]["url"] for m in response.json().get("matches", [])]
    if listed:
        return _result("found", "Google lists a link here as unsafe. Do not open it.", listed=listed)
    return _result("not_found", "Not on Google's unsafe-site list. New scam pages are often not listed yet.")
