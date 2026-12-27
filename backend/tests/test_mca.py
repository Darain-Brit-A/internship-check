import pytest

import load_mca
from app import lookups
from app.checker import check

CSV = 'CIN,CompanyName,CompanyStatus,CompanyStateCode\nU1,FAKE Sample Labs Private Limited,Strike Off,KA\n'


class FakeDB:
    """Stands in for a psycopg connection."""

    def __init__(self, rows, total=1):
        self.rows, self.total, self.calls = rows, total, []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        self.last = [(self.total > 0,)] if "EXISTS" in sql else self.rows
        return self

    def fetchone(self):
        return self.last[0]

    def fetchall(self):
        return self.last


@pytest.mark.parametrize("name", ["Acme Tech Pvt Ltd", "ACME TECH PRIVATE LIMITED", "Acme  Tech", "acme-tech llp"])
def test_names_normalise_the_same(name):
    assert lookups.normalise(name) == "acme tech"


def test_csv_headers_are_mapped(tmp_path):
    path = tmp_path / "m.csv"
    path.write_text(CSV, encoding="utf-8")
    assert list(load_mca.read_rows(path)) == [("U1", "FAKE Sample Labs Private Limited", "fake sample labs", "Strike Off")]


@pytest.mark.parametrize("header", ["CIN,CompanyName,CompanyStatus,Surprise", "CIN,CompanyName"])
def test_unknown_or_missing_headers_fail_loudly(tmp_path, header):
    path = tmp_path / "m.csv"
    path.write_text(header + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="Surprise|CompanyStatus"):
        list(load_mca.read_rows(path))


def test_shipped_sample_loads_and_is_marked_fake():
    rows = list(load_mca.read_rows(load_mca.SAMPLE))
    assert rows and all("FAKE" in row[1] for row in rows)


def test_no_database_is_unavailable(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert lookups.company("Acme Pvt Ltd")["outcome"] == "unavailable"


def test_no_name_is_skipped():
    assert lookups.company(None)["outcome"] == "skipped"


def test_empty_register_is_unavailable_not_not_found():
    assert lookups.company("Acme Pvt Ltd", connect=lambda: FakeDB([], total=0))["outcome"] == "unavailable"


def test_found_and_not_found_use_a_parameterised_query():
    db = FakeDB([("Acme Private Limited", "U1", "Active")])
    result = lookups.company("Acme'; DROP TABLE companies;-- Pvt Ltd", connect=lambda: db)
    assert result["outcome"] == "found" and result["matches"][0]["cin"] == "U1"
    assert all("DROP" not in sql for sql, _ in db.calls)
    assert lookups.company("Nope Ltd", connect=lambda: FakeDB([]))["outcome"] == "not_found"


def test_struck_off_company_adds_points():
    result = check("Join Acme Tech Pvt Ltd as an intern. Interview on Monday at our office.",
                   company_lookup=lambda n: lookups.company(n, connect=lambda: FakeDB([("Acme", "U1", "Strike Off")])),
                   domain_lookup=lambda _: {"outcome": "skipped", "detail": ""},
                   threat_lookup=lambda _: {"outcome": "skipped", "detail": ""})
    assert result["lookups"]["company"]["query"] == "Acme Tech Pvt Ltd"
    assert [s["kind"] for s in result["signs"]] == ["company_struck_off"]
