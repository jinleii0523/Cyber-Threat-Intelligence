"""Indicator risk scoring (0-100). Pure functions so they are trivially testable.

score = 100 * (0.45*reputation + 0.25*confidence + 0.20*recency + 0.10*sightings)
"""

from datetime import UTC, datetime

WEIGHTS = {"reputation": 0.45, "confidence": 0.25, "recency": 0.20, "sightings": 0.10}
RECENCY_HALF_LIFE_DAYS = 15.0


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def recency_factor(last_seen: datetime | None, now: datetime | None = None) -> float:
    """1.0 for 'just seen', decaying to 0.0 over ~60 days. Naive datetimes are UTC."""
    if last_seen is None:
        return 0.0
    now = now or datetime.now(UTC)
    if last_seen.tzinfo is None:
        last_seen = last_seen.replace(tzinfo=UTC)
    age_days = max((now - last_seen).total_seconds() / 86400.0, 0.0)
    # Exponential decay with a 15-day half-life, floored at 0.05.
    return max(0.05, 0.5 ** (age_days / RECENCY_HALF_LIFE_DAYS))


def sightings_factor(sightings: int) -> float:
    """0 -> 0, 10+ sightings -> 1.0 (saturating)."""
    return _clamp(sightings / 10.0, 0.0, 1.0)


def score_indicator(
    *,
    reputation: float = 50.0,
    confidence: float = 50.0,
    last_seen: datetime | None = None,
    sightings: int = 0,
    now: datetime | None = None,
) -> float:
    rep = _clamp(reputation) / 100.0
    conf = _clamp(confidence) / 100.0
    rec = recency_factor(last_seen, now)
    sig = sightings_factor(sightings)
    raw = (
        WEIGHTS["reputation"] * rep
        + WEIGHTS["confidence"] * conf
        + WEIGHTS["recency"] * rec
        + WEIGHTS["sightings"] * sig
    )
    return round(_clamp(raw * 100.0), 1)


def severity_label(score: float) -> str:
    if score >= 80:
        return "critical"
    if score >= 60:
        return "high"
    if score >= 40:
        return "medium"
    return "low"


def should_alert(score: float, threshold: float = 80.0) -> bool:
    return score >= threshold
