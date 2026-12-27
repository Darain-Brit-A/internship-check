from app.checker import check
from app.classifier import classify

SCAM = "Congratulations you have been selected. Pay the registration amount today to receive your offer letter."
REAL = "Thank you for applying. Your interview is scheduled for Tuesday, please bring your college ID card."


def test_scam_wording_scores_higher_than_a_normal_invite():
    assert 0 <= classify(REAL) < 0.5 < classify(SCAM) <= 1


def test_model_adds_at_most_10_points_and_never_subtracts():
    stub = lambda _: {"outcome": "skipped", "detail": ""}
    run = lambda p: check("Please attend the interview on Monday at our Pune office.", company_lookup=stub,
                          domain_lookup=stub, threat_lookup=stub, classify=lambda _: p)["score"]
    assert [run(0.0), run(0.5), run(1.0)] == [0, 0, 10]


def test_api_reports_the_model():
    stub = lambda _: {"outcome": "skipped", "detail": ""}
    result = check(SCAM, company_lookup=stub, domain_lookup=stub, threat_lookup=stub)
    assert result["lookups"]["classifier"]["outcome"] == "found"
    assert any(s["kind"] == "classifier" and 0 < s["points"] <= 10 for s in result["signs"])
