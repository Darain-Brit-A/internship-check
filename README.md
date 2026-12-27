# Internship Check (experimental)

Paste an internship mail, WhatsApp message or link and see known scam signs, with the words that
triggered each one and what to do next. It never says an offer is safe or that a company is a scam.

**Lost money or shared an OTP?** Call the cyber crime helpline **1930** and report at
<https://cybercrime.gov.in>.

A CareerIndia report says AICTE now bars internship fees. We have not verified this.

## Run it (PowerShell)

Needs Python 3.14 and Node 20.9 or newer. Two terminals:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

```powershell
cd frontend
npm ci
npm run dev
```

Open <http://localhost:3000>.

Tests and build:

```powershell
cd backend; .\.venv\Scripts\python -m pytest
cd ..\frontend; npm run build
```

With Docker: copy `.env.example` to `.env`, set `POSTGRES_PASSWORD` (letters and digits), then
`docker compose up --build`.

## Environment variables

| Name | Used by | Meaning |
|---|---|---|
| `DATABASE_URL` | backend | PostgreSQL URL. Unset: company lookup shows "not checked". |
| `SAFE_BROWSING_API_KEY` | backend | Google Safe Browsing key. Unset: unsafe-site check shows "not checked". |
| `TRUST_PROXY` | backend | `1` to rate-limit by the last `X-Forwarded-For` entry. Only behind a proxy. |
| `BACKEND_URL` | frontend | Where `/api` is forwarded. Default `http://127.0.0.1:8000`. **Read at build time.** |
| `POSTGRES_PASSWORD` | compose | Database password. |

The backend reads real environment variables, not `.env` files (compose reads `.env` itself).

## Load the MCA company data

Download the company master data CSV from data.gov.in yourself, then:

```powershell
cd backend
$env:DATABASE_URL = "postgresql://user:password@localhost:5432/internship"
.\.venv\Scripts\python scripts\load_mca.py C:\path\to\companies.csv
```

With compose:

```powershell
docker compose cp C:\path\to\companies.csv backend:/tmp/mca.csv
docker compose exec backend python scripts/load_mca.py /tmp/mca.csv
```

Each load replaces the previous data. The loader expects these headers, and **they are unverified
against the real file**:

- Required: `CIN`, `CompanyName`, `CompanyStatus`
- Ignored: `CompanyROCcode`, `CompanyCategory`, `CompanySubCategory`, `CompanyClass`,
  `AuthorizedCapital`, `PaidupCapital`, `CompanyRegistrationdate_date`, `Registered_Office_Address`,
  `Listingstatus`, `CompanyStateCode`, `CompanyIndian/Foreign Company`, `nic_code`,
  `CompanyIndustrialClassification`

Any other header, or a missing required one, stops the load. Fix the lists in
`scripts/load_mca.py` after looking at the real file. `data/mca_sample.csv` is made-up data for
trying the loader; do not leave it loaded on a real site, or real companies show as "not found".

## Test with classmates

```powershell
.\.venv\Scripts\python scripts\evaluate.py C:\path\to\offers.csv
```

Columns `text`, `expected` (`scam` or `real`), optional `company`. Missed scams and false alarms are
counted separately, by row number. Get consent, remove names and numbers, keep the file out of git.
Do not add these offers to `data/seed_offers.csv`; they are the test set.

## Deploy notes

- Put an HTTPS reverse proxy that **overwrites** `X-Forwarded-For` in front of the frontend. Without
  it, a visitor can send their own value and dodge the per-IP limit (30 a minute); only the overall
  limit (300 a minute) holds, and one visitor can use that up and block everyone else. Compose binds to `127.0.0.1` for this reason.
- Do not expose the backend port.
- Run one backend worker: rate-limit counts are in memory.
- Do not turn on request-body logging in any proxy. Pasted text is personal data.

## Privacy

Pasted text is not stored or logged, and pasted links are never opened. Up to three website domains
go to `rdap.org` (and the registry it redirects to). With a key set, links without query string,
fragment or login go to Google Safe Browsing (v4 Lookup API); the path is still sent. Check Google's
terms: that API is for non-commercial use.

## Limitations

- Rules are word patterns, mostly English with a few Hinglish phrases. Scams worded differently, or
  sent as images, are missed. Honest messages can be flagged.
- Points are judgement calls, not measured probabilities.
- The text model is trained on 40 made-up examples. No accuracy is claimed. It adds at most 10 points.
- The company name is matched exactly after removing "Pvt Ltd" and similar. Scammers can copy a real
  name, so "registered" proves nothing about the sender.
- Domain age uses a simple suffix guess, and some domain endings publish no registration date.
