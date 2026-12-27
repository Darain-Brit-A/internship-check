import time

import pytest

from app.rules import text_signs
from app.checker import check

SCAM = ("Congratulations! You are selected for our internship without any interview. "
        "Pay Rs 1,300 registration fee to rahul.hr@okaxis within 24 hours.")


def stub(**result):
    return lambda _value: {"outcome": "skipped", "detail": "", **result}


def run(text, **lookups):
    args = {"company_lookup": stub(), "domain_lookup": stub(), "threat_lookup": stub(),
            "classify": lambda _t: None}
    args.update(lookups)
    return check(text, **args)


def kinds(result):
    return {s["kind"] for s in result["signs"]}


def test_rs_1300_offer_is_high_risk_and_quotes_evidence():
    result = run(SCAM)
    assert result["level"] == "high"
    assert {"fee_ask", "upi_id", "urgency", "no_interview"} <= kinds(result)
    assert all(s["evidence"] for s in result["signs"])
    assert result["score"] == min(100, sum(s["points"] for s in result["signs"]))


@pytest.mark.parametrize("text", [
    "Pay Rs 500 to confirm your seat.",
    "No interview, pay Rs 500",
    "No interview pay Rs 500 today",
    "A security deposit of ₹2000 is required.",
    "Rs 999 for training kit, refundable.",
    "Registration fees bhejo aaj hi",
    "Pehle 500 rupaye jama karo",
    "If you do not pay the registration fee your offer is cancelled.",
    "Pay Rs 500 to get a stipend of Rs 10,000",
])
def test_fee_asks_fire(text):
    assert "fee_ask" in kinds(run(text))


@pytest.mark.parametrize("text", [
    "There is no registration fee for this programme.",
    "We never ask candidates to pay any fee.",
    "You do not need to pay anything. Registration fee: nil",
    "The stipend is Rs 10,000 per month.",
    "We will pay a stipend of Rs 10,000 per month.",
    "Write to hr@company.com for details about the role.",
    "Never share your OTP with anyone.",
])
def test_negatives_do_not_fire(text):
    assert not kinds(run(text)) & {"fee_ask", "upi_id", "otp_ask"}


@pytest.mark.parametrize("text,kind", [
    ("Please share the OTP you receive", "otp_ask"),
    ("Apna OTP bhejo", "otp_ask"),
    ("Send your Aadhaar card and PAN card copy", "id_ask"),
    ("Share your bank details", "id_ask"),
    ("Fill https://forms.gle/abc123 to apply", "form_or_short_link"),
    ("Apply at bit.ly/xyz", "form_or_short_link"),
    ("https://docs.google.com/forms/d/e/1/viewform", "form_or_short_link"),
    ("Mail your CV to hiring.team@gmail.com", "free_mail"),
    ("Hurry, limited seats", "urgency"),
    ("Aap bina interview select ho gaye hain", "no_interview"),
])
def test_other_signs(text, kind):
    assert kind in kinds(run(text))


def test_each_kind_counts_once_and_score_is_capped():
    text = (SCAM + " Pay the fee. Send OTP. Share your OTP. Share bank details. ") * 3
    result = run(text)
    assert len(result["signs"]) == len(kinds(result))
    assert result["score"] == 100


def test_clean_offer_has_no_known_signs():
    result = run("We reviewed your application and would like to schedule an interview on Monday.")
    assert (result["level"], result["score"]) == ("no_known_signs", 0)


def test_bare_link_is_not_enough_info():
    assert run("https://example.com/careers")["level"] == "not_enough_info"


def test_failed_lookup_adds_nothing_and_says_so():
    def boom(_value):
        raise RuntimeError("secret detail")

    result = run("We would like to schedule an interview with you on Monday.",
                 company_lookup=boom, domain_lookup=boom, threat_lookup=boom, classify=boom)
    assert result["score"] == 0
    for name in ("company", "domain", "threats", "classifier"):
        assert result["lookups"][name]["outcome"] == "unavailable"
    assert "secret" not in str(result)


def test_good_signals_never_lower_the_score():
    old = stub(outcome="found", age_days=5000, domain="example.com", matches=[])
    assert run(SCAM, domain_lookup=old)["score"] == run(SCAM)["score"]


def test_next_steps_always_name_1930_and_the_portal():
    steps = " ".join(run("hello there")["next_steps"])
    assert "1930" in steps and "https://cybercrime.gov.in" in steps


@pytest.mark.parametrize("junk", [
    "a." * 5000, "pay " * 2500, "@" * 10000, "a@" * 5000, "http://[" * 1200,
    "no " * 3300, "share " * 1600, "Pvt Ltd " * 1200, "A " * 5000, "-" * 10000,
])
def test_hostile_input_finishes_quickly(junk):
    start = time.perf_counter()
    run(junk)
    assert time.perf_counter() - start < 2


def test_fee_worded_without_a_pay_verb_is_caught():
    for text in ("There is a nominal fee of 999 to get your offer letter.",
                 "A one-time fee applies before joining.",
                 "Fees of 1500 must reach us before joining."):
        assert "fee_ask" in [s["kind"] for s in text_signs(text)], text
    assert text_signs("There is no nominal fee and no fee of any kind.") == []
