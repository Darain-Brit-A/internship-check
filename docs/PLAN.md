# Internship Check: build plan

Merged from three design passes (karpathy-guidelines, superpowers, mattpocock-skills).

## What was taken from each
- **Karpathy:** simplest build (no ORM, queue or rule plug-ins); good signals never lower the score; classifier capped at 10; flag OTP/password and Aadhaar/PAN asks; never call a company a scam.
- **Superpowers:** rules carry the score and everything else is optional; strip query strings before Safe Browsing; skip domain age for shared hosts; a fee ask plus UPI ID is high risk; ordered test-first tasks.
- **Matt Pocock:** one deep `check()` with fakeable lookups; outcomes `found / not_found / unavailable / skipped`; an empty MCA table is `unavailable`; every sign quotes its evidence.

## Rules that must hold
1. Never say "safe" or "genuine". Lowest band: "No known scam signs found", plus what was not checked.
2. Never fetch a pasted link. Only the domain goes to RDAP; only the URL without query/fragment goes to Safe Browsing.
3. Never store or log pasted text.
4. A failed or unconfigured lookup adds 0 points and is shown as "could not check".
5. Signals only add points. A registered company or an old domain never subtracts.
6. Too little text and no signs (for example a bare link with no evidence) gives `not_enough_info`.

## Layout
```
backend/   app/{main,checker,extract,rules,lookups,classifier}.py
           scripts/{load_mca,train,evaluate}.py  data/{seed_offers.csv,mca_sample.csv}  tests/
frontend/  Next.js App Router, one page; /api/* rewrites to FastAPI
docker-compose.yml  (postgres, backend, frontend)   README.md
```
Plain SQL through psycopg. Without `DATABASE_URL` the company lookup is `unavailable`.

## API
`POST /api/check` `{"text": "...", "company": "optional"}` (1 to 10,000 characters)
```json
{"score": 70,
 "level": "high | caution | no_known_signs | not_enough_info",
 "signs": [{"kind": "fee_ask", "title": "...", "evidence": "...", "points": 60}],
 "lookups": {
   "company": {"outcome": "found|not_found|unavailable|skipped", "query": "...", "detail": "...", "matches": []},
   "domain":  {"outcome": "...", "detail": "..."},
   "threats": {"outcome": "...", "detail": "..."},
   "classifier": {"outcome": "...", "detail": "..."}},
 "next_steps": ["..."]}
```
422 for empty or oversized input, 429 for rate limit, `GET /api/health`. A failed lookup is still 200.

## Scoring (judgement, not calibrated; called "risk points", not a probability)
Safe Browsing listing 80; fee ask 60; OTP/PIN/password ask 60; UPI ID 25; company struck off 25;
domain under 90 days 25, 90 to 365 days 10; Aadhaar/PAN/bank details asked 20; Google Form or link shortener 10;
urgency 10; free-mail sender 10; selected without interview 10; company not found 5; classifier 0 to 10.
Each kind counts once, cap 100. High 60+, caution 20 to 59. Fee ask plus UPI ID is therefore high.

Negatives that must not fire: "no registration fee", "stipend Rs 10,000 per month", `hr@company.com` as UPI.
"No interview, pay Rs 500" must still fire. Include a few Hinglish phrases.

## Classifier
TF-IDF plus logistic regression trained on labelled **synthetic** examples. Shown as experimental,
no accuracy claim, only ever adds points. Classmates' offers are a test set, not training data.

## Slices (test first, commit each)
1. Backend rules, scoring, API
2. Next.js page: paste, result, next steps (1930, cybercrime.gov.in)
3. MCA loader and lookup
4. RDAP and Safe Browsing
5. Classifier
6. Docker Compose, README, classmate evaluation script

## Needs the user (not done by us)
Safe Browsing API key, the MCA company master CSV from data.gov.in, real offers collected with consent, hosting accounts for deploy.
