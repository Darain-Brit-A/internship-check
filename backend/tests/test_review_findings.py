"""Regressions from the backend code review."""
import pytest
from fastapi.testclient import TestClient

from app import extract, main
from app.rules import text_signs


def kinds(text):
    return {s["kind"] for s in text_signs(text)}


@pytest.mark.parametrize("text", [
    "Kindly make a payment of Rs 1500 to confirm your internship.",
    "To confirm your seat, payment of Rs.999 is mandatory.",
    "Internship fee is Rs 1,499 which includes certificate.",
    "Gate pass charges Rs 350 must be paid.",
    "Scan the QR code and pay 499 to book your slot.",
    "Offer letter ke liye 500 rupaye Paytm karo.",
    "Aapko 999 Rs pay karna hoga joining se pehle.",
    "Kindly GPay ₹750 to 9876543210 for your ID card.",
    "Fee: ₹999 (refundable)",
    "Buy our course for Rs 4999 to get the internship certificate and guaranteed placement.",
    "Like YouTube videos and earn Rs 3000 daily. Complete prepaid task of Rs 1000 to unlock.",
    "Please pay the\namount of Rs 999 to confirm.",
])
def test_missed_fee_scams(text):
    assert "fee_ask" in kinds(text)


@pytest.mark.parametrize("text", [
    "Please forward the 6 digit code you received on your phone.",
    "OTP aaya hoga, woh mujhe bhej do.",
])
def test_missed_otp_asks(text):
    assert "otp_ask" in kinds(text)


@pytest.mark.parametrize("text", [
    "Kindly mail a scanned copy of your Aadhaar and PAN.",
    "Aadhaar card aur PAN card ki photo WhatsApp karein.",
])
def test_missed_id_asks(text):
    assert "id_ask" in kinds(text)


@pytest.mark.parametrize("text", [
    "Interns are not required to pay any registration or training fee.",
    "Any demand for registration fee should be reported to us.",
    "If anyone asks you to pay a fee, report it.",
    "We are a payments company. You will work on application fees module.",
    "You will help build our document verification charges dashboard.",
    "The company will reimburse your travel and pay the amount within 30 days.",
    "Set your password using the link and enter your password to log in to the portal.",
    "We will pay 15000 per month as stipend.",
])
def test_genuine_wording_is_not_flagged(text):
    assert not kinds(text) & {"fee_ask", "otp_ask"}


@pytest.mark.parametrize("text", [
    "B.Tech and B.Com students apply.", "ASP.NET and Socket.io", "Thank you.In this role",
])
def test_degrees_and_tech_names_are_not_websites(text):
    assert extract.domains(text) == []


def test_real_bare_domains_still_found():
    assert extract.domains("Visit infosys.com or t.co/abc and CAREERS.EXAMPLE.IN") == [
        "infosys.com", "example.in"]


def test_chunked_body_is_rejected():
    main.hits.clear()
    response = TestClient(main.app).post(
        "/api/check", content=b'{"text":"hello"}',
        headers={"content-type": "application/json", "content-length": "5",
                 "transfer-encoding": "chunked"})
    assert response.status_code == 411


@pytest.mark.parametrize("text", [
    "Monthly pay 15000 per month.", "Take home pay 20000 plus benefits.", "Stipend pay Rs 10000 monthly.",
    "Our platform handles payment of Rs 500 crore daily.", "You will receive a payment of Rs 8000 every month.",
    "We buy and sell goods worth Rs 5000.", "Enter the 6 digit code from our coding test.",
])
def test_money_and_code_talk_is_not_flagged(text):
    assert not kinds(text) & {"fee_ask", "otp_ask"}
