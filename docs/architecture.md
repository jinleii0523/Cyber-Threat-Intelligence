# ThreatLens Architecture

ThreatLens is a Cyber Threat Intelligence (CTI) dashboard for SOC teams, composed of a
Next.js frontend, a FastAPI backend, Celery workers, PostgreSQL, Redis and OpenSearch.

## Runtime topology

| Component | Technology | Port | Responsibility |
|-----------|------------|------|----------------|
| `frontend` | Next.js 15 + React 19 + Tailwind | 3000 | Four role dashboards, search, live alerts |
| `api` | FastAPI + Uvicorn | 8000 | REST `/api/v1`, WebSocket `/api/v1/ws/alerts` |
| `worker` | Celery | – | Feed polling, enrich, score, correlate |
| `scheduler` | Celery beat | – | 15-min feed poll, daily TTL expiry |
| `postgres` | PostgreSQL 16 | 5432 | System of record (18 core tables) |
| `redis` | Redis 7 | 6379 | Enrichment cache + alert pub/sub |
| `opensearch` | OpenSearch 2.15 | 9200 / 9600 | Full-text + faceted indicator search |
| `opensearch-dashboards` | OpenSearch Dashboards 2.15 | 5601 | Optional dev index debugging |

## Data flow

```
feeds (OTX, AbuseIPDB, URLhaus, MalwareBazaar, ThreatFox, Feodo, CISA KEV)
   │  fetch (header or query auth)
   ▼
normalise  ──►  dedupe (value+type, merge provenance)
   │
   ▼
enrich (AbuseIPDB/GreyNoise/Shodan/VirusTotal/OTX, Redis-cached)
   │
   ▼
score (0–100: reputation, confidence, recency, sightings)
   │
   ├──► PostgreSQL (indicators, enrichments, sources)
   ├──► OpenSearch (threatlens-indicators index)
   └──► correlate (security_events, threshold)
            │
            ▼
        alerts ──► Redis pub/sub ──► WebSocket ──► dashboards
```

## Backend layout

- `app/core` – settings, JWT/bcrypt security, logging, rate limiting
- `app/db` – declarative base, session factory, portable column types
- `app/models` – SQLAlchemy 2.0 ORM (18 tables from the PRD)
- `app/schemas` – Pydantic v2 request/response models
- `app/api/v1` – routers: auth, indicators, search, reputation, hash, domains,
  alerts, incidents, reports, feeds, export, ws, health
- `app/services` – ingestion, normalise, dedupe, enrichment, scoring,
  correlation, search, realtime, export, audit
- `app/workers` – Celery app and tasks

## Security model

- JWT access (15 min) + refresh (7 days) tokens; bcrypt password hashing.
- Role-based access control: 6 roles mapped to fine-grained permissions.
- `audit_log` is append-only: a PostgreSQL trigger rejects UPDATE/DELETE in
  addition to revoked grants.
- Secrets live in `.env` locally / a cloud secret manager in production.
- CORS is restricted to the configured frontend origin.
