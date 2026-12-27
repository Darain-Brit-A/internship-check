"""TF-IDF + logistic regression on made-up examples. Experimental: no accuracy claim.

Trained in memory on first use (well under a second), so there is no pickled model to ship or load.
"""
import csv
from functools import lru_cache
from pathlib import Path

SEED = Path(__file__).resolve().parents[1] / "data" / "seed_offers.csv"


@lru_cache(maxsize=1)
def _model():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline

    with open(SEED, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    model = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True),
                          LogisticRegression(alpha=0.2))
    return model.fit([r["text"] for r in rows], [r["label"] == "scam" for r in rows])


def classify(text: str) -> float | None:
    """Probability that the text reads like the scam examples."""
    return float(_model().predict_proba([text])[0, 1])
