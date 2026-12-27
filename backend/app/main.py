"""HTTP API. Pasted text is never stored or logged."""
import os
import time

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from app.checker import check

MAX_BODY = 100_000  # bytes; 10,000 characters fit even fully \u-escaped
RATE_LIMIT, WINDOW = 30, 60  # requests per IP per seconds
TRUST_PROXY = os.getenv("TRUST_PROXY") == "1"

# shortcut: in-process counters; move to a shared store if more than one worker serves traffic.
hits: dict[str, list[float]] = {}

app = FastAPI(title="Internship Check", docs_url=None, redoc_url=None, openapi_url=None)


class CheckRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=10_000)
    company: str | None = Field(default=None, max_length=200)


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if TRUST_PROXY and forwarded:
        return forwarded.split(",")[-1].strip()  # the entry our own proxy added
    return request.client.host if request.client else "unknown"


def limited(ip: str) -> bool:
    now = time.monotonic()
    if len(hits) > 10_000:
        for key in [k for k, v in hits.items() if now - v[-1] > WINDOW]:
            del hits[key]
    recent = [t for t in hits.get(ip, []) if now - t < WINDOW]
    allowed = len(recent) < RATE_LIMIT
    if allowed:
        recent.append(now)
    hits[ip] = recent
    return not allowed


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length")
        if length is None or not length.isdigit():
            return JSONResponse({"detail": "Content-Length required."}, 411)
        if int(length) > MAX_BODY:
            return JSONResponse({"detail": "Request too large."}, 413)
        if limited(client_ip(request)):
            return JSONResponse({"detail": "Too many checks. Wait a minute and try again."}, 429,
                                headers={"Retry-After": str(WINDOW)})
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_request: Request, _exc: RequestValidationError):
    # The default handler echoes the input back; do not.
    return JSONResponse({"detail": "Paste between 1 and 10,000 characters (company name up to 200)."}, 422)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/check")
def check_offer(body: CheckRequest):
    return check(body.text, body.company)
