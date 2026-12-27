import pytest

import evaluate


def test_missed_scams_and_false_alarms_are_reported_separately(tmp_path):
    path = tmp_path / "offers.csv"
    path.write_text("text,expected\nflag me,scam\nlet through,scam\nflag me,real\nlet through,real\n"
                    "let through,real\n", encoding="utf-8")
    fake = lambda text, company=None: {"level": "caution" if text == "flag me" else "no_known_signs"}
    report = evaluate.evaluate(path, check=fake)
    assert report == {"scams": 2, "real": 3, "missed": [3], "false_alarms": [4]}


@pytest.mark.parametrize("body", ["text,label\nx,scam\n", "text,expected\nx,maybe\n"])
def test_bad_file_fails_loudly(tmp_path, body):
    path = tmp_path / "offers.csv"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(SystemExit):
        evaluate.evaluate(path, check=lambda *_: {"level": "high"})
