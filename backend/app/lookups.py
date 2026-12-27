"""Outside lookups. Each returns {"outcome": found|not_found|unavailable|skipped, "detail": str, ...}."""
import os
import re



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


def domain(names: list[str]) -> dict:
    return {"outcome": "unavailable", "detail": "Domain age check is not set up yet."}


def threats(links: list[str]) -> dict:
    return {"outcome": "unavailable", "detail": "Unsafe-site check is not set up yet."}
