import os

# Tests must never reach a real database or service.
os.environ.pop("DATABASE_URL", None)
os.environ.pop("SAFE_BROWSING_API_KEY", None)
