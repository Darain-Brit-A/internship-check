"""Compare the checker with your classmates' own labels.

Usage: python scripts/evaluate.py offers.csv
Columns: text, expected (scam or real), and optionally company.
Only row numbers are printed, never the offers. Collect offers with consent and keep the file out of git.
Runs the same lookups as the site, so domains go to RDAP (and links to Safe Browsing if a key is set).
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.checker import check as real_check  # noqa: E402

FLAGGED = {"high", "caution"}


def evaluate(path, check=real_check) -> dict:
    report = {"scams": 0, "real": 0, "missed": [], "false_alarms": []}
    with open(path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not {"text", "expected"} <= set(reader.fieldnames or []):
            sys.exit("The CSV needs 'text' and 'expected' columns.")
        for number, row in enumerate(reader, start=2):  # row 1 is the header
            expected = (row["expected"] or "").strip().lower()
            if expected not in ("scam", "real"):
                sys.exit(f"Row {number}: 'expected' must be scam or real.")
            flagged = check((row["text"] or "")[:10_000], row.get("company") or None)["level"] in FLAGGED
            report["scams" if expected == "scam" else "real"] += 1
            if expected == "scam" and not flagged:
                report["missed"].append(number)
            elif expected == "real" and flagged:
                report["false_alarms"].append(number)
    return report


def main(path):
    r = evaluate(path)
    print(f"Missed scams: {len(r['missed'])} of {r['scams']}  rows: {r['missed']}")
    print(f"False alarms: {len(r['false_alarms'])} of {r['real']}  rows: {r['false_alarms']}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
