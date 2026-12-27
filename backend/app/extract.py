"""Pull links, emails and company names out of pasted text. Every pattern is bounded."""
import re
from urllib.parse import urlsplit

_TLDS = "com|in|org|net|co|xyz|online|site|info|io|ly|gle|tech|live|top|club|me|app|biz|shop|work"
URL_RE = re.compile(
    r"(?:https?://|www\.)[^\s<>\"']{1,2000}"
    rf"|(?<![@\w.-])(?:[a-z0-9-]{{1,63}}\.){{1,4}}(?:{_TLDS})\b(?![@-]|\.\w)(?:/[^\s<>\"']{{0,500}})?",
    re.I,
)
EMAIL_RE = re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@((?:[\w-]{1,63}\.){1,5}[a-z]{2,24})", re.I)
COMPANY_RE = re.compile(
    r"\b((?:[A-Z][\w&.'-]{0,40} {1,3}){1,6}"
    r"(?:(?i:private limited|pvt\.? {0,3}ltd\.?|limited|llp)))(?!\w)"
)

FREE_MAIL = {"gmail.com", "yahoo.com", "yahoo.in", "yahoo.co.in", "outlook.com", "hotmail.com",
             "live.com", "rediffmail.com", "protonmail.com", "proton.me", "icloud.com"}
SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "cutt.ly", "rb.gy", "is.gd", "shorturl.at",
              "goo.gl", "lnkd.in"}
# Domains whose age says nothing about who wrote the page.
SHARED_HOSTS = SHORTENERS | FREE_MAIL | {
    "google.com", "forms.gle", "github.io", "wixsite.com", "weebly.com", "blogspot.com",
    "wordpress.com", "vercel.app", "netlify.app", "web.app", "firebaseapp.com", "linkedin.com",
    "whatsapp.com", "wa.me", "t.me", "telegram.me", "cybercrime.gov.in",
}
_SECOND_LEVEL = {"co", "ac", "org", "net", "gov", "edu", "res", "ind", "firm", "gen"}
_SHARED_SUFFIXES = ("github.io", "wixsite.com", "weebly.com", "blogspot.com", "wordpress.com",
                    "vercel.app", "netlify.app", "web.app", "firebaseapp.com")


def split_url(url: str) -> tuple[str, str, str] | None:
    """(scheme, host[:port], path) without userinfo, query or fragment; None if unparseable."""
    try:
        parts = urlsplit(url if "://" in url else f"http://{url}")
        host, port = parts.hostname, parts.port
    except ValueError:
        return None
    if not host:
        return None
    return parts.scheme.lower(), host + (f":{port}" if port else ""), parts.path


_TECH_NAMES = {"asp.net", "socket.io"}


def _is_link(url: str) -> bool:
    """A bare "name.tld" must not be a degree (B.Com), a tech name or a missing space (you.In)."""
    if "://" in url or url.lower().startswith("www."):
        return True
    host = url.split("/")[0]
    if host.lower() in SHORTENERS:
        return True
    labels = host.split(".")
    tld = labels[-1]
    return len(labels[0]) > 1 and tld in (tld.lower(), tld.upper()) and host.lower() not in _TECH_NAMES


def urls(text: str) -> list[str]:
    found = (m.group(0).rstrip(".,;:!?)]}'\"") for m in URL_RE.finditer(text))
    return list(dict.fromkeys(u for u in found if split_url(u) and _is_link(u)))


def registrable(host: str) -> str | None:
    # shortcut: suffix guess instead of the Public Suffix List; add `publicsuffix2` if it misfires.
    host = host.split(":")[0].lower().rstrip(".")
    if not re.fullmatch(r"(?:[a-z0-9-]{1,63}\.){1,10}[a-z][a-z0-9-]{1,62}", host):
        return None
    if host.endswith(_SHARED_SUFFIXES):
        return None
    labels = host.split(".")
    keep = 3 if len(labels) > 2 and len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL else 2
    domain = ".".join(labels[-keep:])
    return None if domain in SHARED_HOSTS or host in SHARED_HOSTS else domain


def domains(text: str) -> list[str]:
    hosts = [split_url(u)[1] for u in urls(text)]
    hosts += [m.group(1) for m in EMAIL_RE.finditer(text)]
    return list(dict.fromkeys(d for d in map(registrable, hosts) if d))


def company_name(text: str) -> str | None:
    match = COMPANY_RE.search(text)
    if not match:
        return None
    name = re.sub(r"^(?:(?:At|From|Join|The|Dear|Welcome|To|By|With|Our) +)+", "", match.group(1))
    return name[:200]
