# Scoring Model

Every indicator receives a risk score from **0 to 100** (`app/services/scoring.py`).

```
score = 100 × (0.45·reputation + 0.25·confidence + 0.20·recency + 0.10·sightings)
```

| Component | Weight | Input | Normalisation |
|-----------|--------|-------|---------------|
| Reputation | 45% | Enrichment consensus (AbuseIPDB confidence, VT malicious ratio, OTX/GreyNoise signals) | 0–100 → 0–1 |
| Confidence | 25% | Source confidence, highest across feed provenance | 0–100 → 0–1 |
| Recency | 20% | Time since last seen | Exponential decay, 15-day half-life, floor 0.05 |
| Sightings | 10% | Internal/external observations | `min(sightings/10, 1)` |

## Recency factor

```
recency = max(0.05, 0.5 ^ (age_days / 15))
```

A fresh indicator scores 1.0; one seen 15 days ago scores 0.5; one seen 60 days ago ~0.06.

## Severity bands

| Score | Label | Response |
|-------|-------|----------|
| ≥ 80 | critical | Alert raised automatically (`SEVERITY_ALERT_THRESHOLD`) |
| 60–79 | high | Alert if correlated with internal telemetry |
| 40–59 | medium | Queue for analyst review |
| < 40 | low | Informational |

## Worked example

An IP with AbuseIPDB confidence 92, source confidence 70, last seen today, 4 sightings:

```
0.45·0.92 + 0.25·0.70 + 0.20·1.0 + 0.10·0.4 = 0.414 + 0.175 + 0.20 + 0.04 = 0.829 → score 82.9 (critical)
```

## Alerting

- `should_alert(score, threshold)` gates threshold alerts.
- Correlation creates an alert when an indicator matches `security_events`
  (`source_ip`, `destination_ip` or `hostname`).
- Alerts are deduplicated per indicator+title while open/acknowledged.

## Tuning

Weights are constants at the top of `scoring.py`; the threshold lives in
`SEVERITY_ALERT_THRESHOLD`. Unit tests in `tests/unit/test_scoring.py` pin the
behaviour (bounds, monotonicity, decay, bands).
