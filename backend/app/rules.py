"""Text rules. Points are judgement, not calibrated probabilities."""
import re

from app import extract

POINTS = {
    "unsafe_link": 80, "fee_ask": 60, "otp_ask": 60, "upi_id": 25, "company_struck_off": 25,
    "new_domain": 25, "young_domain": 10, "id_ask": 20, "form_or_short_link": 10, "urgency": 10,
    "free_mail": 10, "no_interview": 10, "company_not_found": 5,
}
TITLES = {
    "unsafe_link": "Link is on Google's unsafe-site list",
    "fee_ask": "Asks you to pay money",
    "otp_ask": "Asks for an OTP, PIN or password",
    "upi_id": "Has a UPI ID to pay into",
    "company_struck_off": "Company is struck off in the MCA register",
    "new_domain": "Website domain is under 90 days old",
    "young_domain": "Website domain is under a year old",
    "id_ask": "Asks for Aadhaar, PAN or bank details",
    "form_or_short_link": "Uses a Google Form or shortened link",
    "urgency": "Pushes you to act quickly",
    "free_mail": "Uses a free email address",
    "no_interview": "Says you are selected without an interview",
    "company_not_found": "Company name not found in the MCA register data",
}


def sign(kind: str, evidence: str, points: int | None = None, title: str | None = None) -> dict:
    return {"kind": kind, "title": title or TITLES[kind], "evidence": evidence[:200],
            "points": POINTS[kind] if points is None else points}


_FLAGS = re.I
# Commas inside numbers (1,300) and dots inside "Rs." must not split a clause.
_CLAUSE = re.compile(r"[\n!?;]+|(?<!\brs)(?<!\bpvt)(?<!\bltd)\.(?=\s|$)|,(?!\d)|\bbut\b", _FLAGS)

_MONEY = (r"(?:₹ ?\d[\d,]{0,9}|\b(?:rs\.?|inr) ?\d[\d,]{0,9}"
          r"|\b\d[\d,]{0,9} ?(?:rs\b|rupees|rupaye|/-))")
_PURPOSE = (r"(?:registration|security|training|processing|certificate|certification|application|"
            r"joining|verification|enrol?lment|document|kit)")
_FEE_WORD = r"(?:fees?|charges?|deposit|amount|money)"
_GAP = r"(?:\W{1,5}\w{1,30}){0,5}?\W{0,5}"
_CUE = (r"(?:₹|\b(?:rs|inr|pay|paid|required|applies|applicable|mandatory|must|only|before|"
        r"refundable|bharo|bhejo|jama)\b|\d{3,}|\bto (?:get|confirm|join|book)\b)")

_FEE = [re.compile(p, _FLAGS) for p in (
    rf"\b(?:pay|gpay|paytm|phonepe|deposit|send|transfer|remit)\b{_GAP}(?:{_MONEY}|\b{_FEE_WORD}\b)",
    rf"\b{_PURPOSE} {{1,3}}(?:fees?|charges?|deposit|amount)\b(?=.{{0,60}}{_CUE})",
    rf"{_CUE}.{{0,60}}?\b{_PURPOSE} {{1,3}}(?:fees?|charges?|deposit|amount)\b",
    rf"\b(?:make|send|complete)\b.{{0,20}}?\bpayment of {_MONEY}",
    rf"\bpayment of {_MONEY}(?=.{{0,40}}\b(?:to (?:confirm|book|get|join)|mandatory|required|must)\b)",
    rf"\b(?:fees?|charges?)\b\W{{0,3}}(?:(?:is|are) )?{_MONEY}",
    r"\b(?:pay|gpay|paytm|phonepe)\b {1,3}\d{2,6}\b(?! ?(?:%|days?|hours?|hrs|weeks?|months?))",
    rf"{_MONEY}\W{{1,3}}(?:(?:paytm|gpay|phonepe|pay) )?(?:karo|karna|kare|karein|kijiye)\b",
    rf"\bbuy\b.{{0,40}}?\b(?:course|kit|certificate|training|package)\b.{{0,40}}?{_MONEY}",
    r"\bprepaid task",
    r"\b(?:nominal|one[- ]time|refundable) {1,3}(?:fees?|charges?|deposit|amount)\b",
    rf"\b(?:fees?|charges?|deposit) of (?:{_MONEY}|\d[\d,]{{1,9}}\b)",
    rf"{_MONEY} {{0,3}}(?:(?:for|as|towards) {{1,3}}(?:the |your |a )?)?{_PURPOSE}\b",
    rf"\b(?:fees?|paise|paisa|rupaye|rupees|rs ?\d{{1,7}}){_GAP}(?:bhejo|bhejiye|jama|bharo|do\b|dijiye)",
)]
_OTP = [re.compile(p, _FLAGS) for p in (
    r"\b(?:share|send|tell|give|enter|provide|forward|bhejo|batao)\b.{0,40}?\b(?:otp|cvv|password|\d[- ]?digit code(?=.{0,30}\b(?:received|phone|sms|mobile)\b)|(?:upi |atm )?pin(?! ?code))\b",
    r"\b(?:otp|cvv|password|(?:upi |atm )?pin(?! ?code))\b.{0,40}?\b(?:share|send|bhej ?do|bhej dijiye|bhejo|bhejiye|batao|bataiye)\b",
)]
_ID_WORD = r"(?:aadh?aar|pan (?:card|number|no\b|copy)|bank (?:account )?details|account number|passbook)"
_ID = [re.compile(p, _FLAGS) for p in (
    rf"\b(?:send|share|submit|upload|provide|attach|whatsapp|mail|email|forward|bhejo)\b.{{0,60}}?\b{_ID_WORD}",
    rf"\b{_ID_WORD}.{{0,60}}?\b(?:send|share|submit|upload|whatsapp|bhejo|bhejiye)\b",
)]
_URGENCY = [re.compile(
    r"\b(?:urgent(?:ly)?|immediately|within \d{1,3} ?(?:hours?|hrs?|minutes|mins)|last date today|"
    r"today only|limited (?:seats|slots)|hurry|offer expires|jaldi|turant)\b", _FLAGS)]
_NO_INTERVIEW = [re.compile(p, _FLAGS) for p in (
    r"\b(?:selected|shortlisted|hired|offer)\b.{0,100}?\b(?:without (?:an |any )?interview|no interview)\b",
    r"\b(?:without (?:an |any )?interview|no interview)\b.{0,100}?\b(?:selected|shortlisted|hired)\b",
    r"\bbina interview\b",
)]

# "no registration fee", "we never ask you to pay", "do not share your OTP"
_NEGATED_BEFORE = re.compile(
    r"\b(?:no|not|never|zero|without|nil|don'?t|doesn'?t|won'?t|nahi)\b"
    r"(?:\W{1,3}(?:any|a|an|the|of|to|need|needs|required|have|has|will|we|ever|you|your|our|us|"
    r"required|are|is|or|candidates|students|interns|ask|asks|asked|charge|charged|pay|share|send|"
    r"registration|security|training|processing|application|joining|certificate)){0,6}\W{0,3}$", _FLAGS)
_NEGATED_AFTER = re.compile(
    r"^(?:\W{0,3}(?:fees?|charges?))?\W{0,3}(?:is |are )?(?:not (?:required|needed|applicable|charged)|"
    r"nil\b|zero\b|waived|none\b)", _FLAGS)
# The offer paying the student is not a fee ask.
_WE_PAY = re.compile(r"\b(?:we|company|they)\b(?: {1,3}(?:will|shall|also))? {0,3}$", _FLAGS)


# Fraud warnings in genuine offers: "if anyone asks you to pay, report it".
_WARNING = re.compile(r"\b(?:if (?:anyone|anybody|someone) (?:asks?|demands?)|any (?:demand|request) for)\b"
                      r"[^.!?\n]{0,150}", _FLAGS)
_REIMBURSE = re.compile(r"\b(?:we|company|they)\b[^.]{0,20}\breimburse\b[^.]{0,40}\band {1,3}$", _FLAGS)
_SALARY = re.compile(r"\b(?:stipend|salary|monthly|take[- ]home)\W{0,3}$", _FLAGS)
_LOGIN = re.compile(r"\b(?:log ?in|sign ?in)\b", _FLAGS)


def _first_match(patterns: list, clauses: list[str]) -> str | None:
    for clause in clauses:
        conditional = clause.lower().startswith("if ")  # "if you do not pay..." is still an ask
        for pattern in patterns:
            for match in pattern.finditer(clause):
                before = clause[max(0, match.start() - 80):match.start()]
                if not conditional and (_NEGATED_BEFORE.search(before)
                                        or _NEGATED_AFTER.search(clause[match.end():match.end() + 40])):
                    continue
                found = match.group(0).lower()
                if found.startswith("pay") and (_WE_PAY.search(before) or _REIMBURSE.search(before)
                                                or _SALARY.search(before)
                                                or "stipend" in found
                                                or "salary" in found):
                    continue
                if "password" in found and _LOGIN.search(clause):
                    continue
                return clause
    return None


_UPI = re.compile(r"(?<![\w.-])[\w.-]{2,64}@[a-z]{2,20}(?![\w@-]|\.\w)", _FLAGS)


def text_signs(text: str) -> list[dict]:
    # A wrapped line is one sentence; warnings about fraud are not asks.
    asked = _WARNING.sub(" ", re.sub(r"(?<=[a-z]) *\r?\n *(?=[a-z])", " ", text))
    clauses = [c.strip() for c in _CLAUSE.split(asked) if c and c.strip()]
    sentences = [c.strip() for c in re.split(r"[\n.!?;]+|\bbut\b", asked) if c.strip()]
    signs = []
    for kind, patterns in (("fee_ask", _FEE), ("otp_ask", _OTP), ("id_ask", _ID),
                           ("urgency", _URGENCY), ("no_interview", _NO_INTERVIEW)):
        # "selected ... without interview" spans commas, so it looks at whole lines.
        parts = text.splitlines() if kind == "no_interview" else clauses
        if kind == "no_interview":
            found = next((m.group(0) for line in parts for p in patterns if (m := p.search(line))), None)
        else:
            # "OTP aaya hoga, woh mujhe bhej do" spans a comma.
            found = _first_match(patterns, sentences if kind == "otp_ask" else parts)
        if found:
            signs.append(sign(kind, found))
    if upi := _UPI.search(text):
        signs.append(sign("upi_id", upi.group(0)))
    for url in extract.urls(text):
        _, host, path = extract.split_url(url)
        host = host.split(":")[0].removeprefix("www.")
        if (host in extract.SHORTENERS or host == "forms.gle"
                or (host == "docs.google.com" and path.startswith("/forms"))):
            signs.append(sign("form_or_short_link", url))
            break
    for email in extract.EMAIL_RE.finditer(text):
        if email.group(1).lower() in extract.FREE_MAIL:
            signs.append(sign("free_mail", email.group(0)))
            break
    return signs
