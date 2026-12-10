from datetime import UTC, datetime, timedelta

from app.services.scoring import (
    recency_factor,
    score_indicator,
    severity_label,
    should_alert,
    sightings_factor,
)


def test_score_is_bounded():
    assert 0 <= score_indicator(reputation=0, confidence=0, sightings=0) <= 100
    assert 0 <= score_indicator(reputation=100, confidence=100, sightings=100) <= 100


def test_higher_reputation_means_higher_score():
    low = score_indicator(reputation=10, confidence=50)
    high = score_indicator(reputation=90, confidence=50)
    assert high > low


def test_recency_decays_with_age():
    now = datetime.now(UTC)
    fresh = recency_factor(now, now)
    month_old = recency_factor(now - timedelta(days=30), now)
    assert fresh == 1.0
    assert 0 < month_old < fresh


def test_naive_datetimes_are_treated_as_utc():
    now = datetime.now(UTC)
    naive = now.replace(tzinfo=None)
    assert recency_factor(naive, now) == 1.0


def test_missing_last_seen_scores_zero_recency():
    assert recency_factor(None) == 0.0


def test_sightings_saturate():
    assert sightings_factor(0) == 0.0
    assert sightings_factor(5) == 0.5
    assert sightings_factor(10) == 1.0
    assert sightings_factor(500) == 1.0


def test_severity_labels():
    assert severity_label(95) == "critical"
    assert severity_label(80) == "critical"
    assert severity_label(79) == "high"
    assert severity_label(60) == "high"
    assert severity_label(59) == "medium"
    assert severity_label(40) == "medium"
    assert severity_label(39) == "low"


def test_alert_threshold():
    assert should_alert(80, 80)
    assert not should_alert(79.9, 80)
