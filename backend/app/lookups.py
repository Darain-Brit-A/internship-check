"""Outside lookups. Each returns {"outcome": found|not_found|unavailable|skipped, "detail": str, ...}."""


def company(name: str | None) -> dict:
    return {"outcome": "unavailable", "detail": "Company register is not set up yet.", "matches": []}


def domain(names: list[str]) -> dict:
    return {"outcome": "unavailable", "detail": "Domain age check is not set up yet."}


def threats(links: list[str]) -> dict:
    return {"outcome": "unavailable", "detail": "Unsafe-site check is not set up yet."}
