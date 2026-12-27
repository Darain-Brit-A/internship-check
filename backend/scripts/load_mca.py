"""Load an MCA company master CSV into PostgreSQL (replaces what is there).

Usage: DATABASE_URL=postgresql://... python scripts/load_mca.py path/to/file.csv
The header names below are UNVERIFIED against the real data.gov.in file.
"""
import csv
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.lookups import normalise  # noqa: E402

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "mca_sample.csv"

REQUIRED = {"CIN": "cin", "CompanyName": "name", "CompanyStatus": "status"}
IGNORED = {
    "CompanyROCcode", "CompanyCategory", "CompanySubCategory", "CompanyClass", "AuthorizedCapital",
    "PaidupCapital", "CompanyRegistrationdate_date", "Registered_Office_Address", "Listingstatus",
    "CompanyStateCode", "CompanyIndian/Foreign Company", "nic_code", "CompanyIndustrialClassification",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS companies (cin text, name text NOT NULL, name_norm text NOT NULL, status text NOT NULL);
CREATE INDEX IF NOT EXISTS companies_name_norm ON companies (name_norm);
"""


def read_rows(path):
    """Yield (cin, name, name_norm, status); exit on any header we do not know."""
    with open(path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = set(reader.fieldnames or [])
        unknown, missing = headers - set(REQUIRED) - IGNORED, set(REQUIRED) - headers
        if unknown or missing:
            sys.exit(f"CSV headers do not match. Unknown: {sorted(unknown)}. Missing: {sorted(missing)}. "
                     "Update REQUIRED/IGNORED in scripts/load_mca.py after checking the file.")
        for row in reader:
            name = (row["CompanyName"] or "").strip()
            if name:
                yield (row["CIN"] or "").strip(), name, normalise(name), (row["CompanyStatus"] or "").strip()


def main(path):
    import psycopg

    url = os.getenv("DATABASE_URL") or sys.exit("Set DATABASE_URL first.")
    with psycopg.connect(url) as conn:  # one transaction: a bad file leaves the old data in place
        conn.execute(SCHEMA)
        conn.execute("TRUNCATE companies")
        count = 0
        with conn.cursor().copy("COPY companies (cin, name, name_norm, status) FROM STDIN") as copy:
            for row in read_rows(path):
                copy.write_row(row)
                count += 1
    print(f"Loaded {count} companies.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
