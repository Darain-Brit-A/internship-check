"""One deep function: check(text) -> score, reasons, lookups, next steps."""
import logging

from app import classifier, extract, lookups
from app.rules import sign, text_signs

log = logging.getLogger(__name__)

HIGH, CAUTION, MIN_WORDS = 60, 20, 8


def _safely(lookup, value, **fallback) -> dict:
    try:
        return lookup(value)
    except Exception as exc:  # any failed lookup is "could not check", never an error page
        log.warning("lookup failed: %s", type(exc).__name__)  # never the message: may hold user data
        return {"outcome": "unavailable", "detail": "Could not check.", **fallback}


def _classify(classify, text: str) -> tuple[dict, list[dict]]:
    try:
        probability = classify(text)
    except Exception as exc:
        log.warning("classifier failed: %s", type(exc).__name__)
        probability = None
    if probability is None:
        return {"outcome": "unavailable", "detail": "Text model not available."}, []
    points = round(max(0.0, probability - 0.5) * 20)
    detail = f"Experimental model trained on made-up examples. Added {points} risk points."
    signs = [sign("classifier", "Overall wording resembles the made-up scam examples.", points,
                  "Experimental text model")] if points else []
    return {"outcome": "found" if points else "not_found", "detail": detail}, signs


def _next_steps(level: str) -> list[str]:
    steps = []
    if level in ("high", "caution"):
        steps += ["Do not pay, and do not share an OTP, PIN or ID documents.",
                  "Tell your college placement cell before replying."]
    else:
        steps += ["Confirm the offer through contact details you find yourself, not ones in the message."]
    return steps + ["If you already paid or shared an OTP, call the cyber crime helpline 1930 right away.",
                    "Report it at https://cybercrime.gov.in and keep screenshots and payment receipts."]


def check(text: str, company: str | None = None, *, company_lookup=None, domain_lookup=None,
          threat_lookup=None, classify=None) -> dict:
    signs = text_signs(text)
    name = (company or "").strip() or extract.company_name(text)
    found_company = _safely(company_lookup or lookups.company, name, matches=[])
    found_company["query"] = name or ""
    found_domain = _safely(domain_lookup or lookups.domain, extract.domains(text))
    found_threats = _safely(threat_lookup or lookups.threats, extract.urls(text))

    if listed := found_threats.get("listed"):
        signs.append(sign("unsafe_link", listed[0]))
    if (age := found_domain.get("age_days")) is not None and age < 365:
        signs.append(sign("new_domain" if age < 90 else "young_domain",
                          f"{found_domain.get('domain')} was registered {age} days ago"))
    matches = found_company.get("matches") or []
    if matches and all("strike" in m["status"].lower() or "struck" in m["status"].lower() for m in matches):
        signs.append(sign("company_struck_off", f"{matches[0]['name']}: {matches[0]['status']}"))
    elif found_company["outcome"] == "not_found":
        signs.append(sign("company_not_found", name))

    words = extract.URL_RE.sub(" ", text).split()
    too_little = not signs and len(words) < MIN_WORDS
    model, model_signs = ({"outcome": "skipped", "detail": "Too little text."}, []) if too_little \
        else _classify(classify or classifier.classify, text)
    signs += model_signs
    signs.sort(key=lambda s: -s["points"])

    score = min(100, sum(s["points"] for s in signs))
    level = ("high" if score >= HIGH else "caution" if score >= CAUTION
             else "not_enough_info" if too_little else "no_known_signs")
    return {"score": score, "level": level, "signs": signs,
            "lookups": {"company": found_company, "domain": found_domain,
                        "threats": found_threats, "classifier": model},
            "next_steps": _next_steps(level)}
