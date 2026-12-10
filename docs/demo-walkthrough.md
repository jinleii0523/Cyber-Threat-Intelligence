# Demo Walkthrough

A 10-minute tour of ThreatLens after the stack is up and seeded.

## 0. Prerequisites

```powershell
cd R:\github_repos\Internmo-Projects\internmo-3
copy .env.example .env
docker compose up -d postgres redis opensearch
docker compose up --build        # or run api/worker/frontend natively
```

Then, once the API is healthy (`http://localhost:8000/api/v1/health`):

```powershell
docker compose exec api python -m scripts.seed
```

## 1. Log in

Open http://localhost:3000 and sign in with a demo account:

| Role | Email | Password |
|------|-------|----------|
| Administrator | admin@threatlens.io | Admin123! |
| Security Engineer | engineer@threatlens.io | Engineer123! |
| Incident Responder | responder@threatlens.io | Responder123! |
| Threat Hunter | hunter@threatlens.io | Hunter123! |
| SOC Analyst | analyst@threatlens.io | Analyst123! |
| Executive (read-only) | executive@threatlens.io | Executive123! |

## 2. Executive dashboard

`/executive` shows average risk score, critical count, intake trend, threat mix
and the geographic heatmap. Login as the Executive user: mutation controls
elsewhere will return **403**, proving server-side RBAC.

## 3. SOC queue and live alerts

1. `/soc` lists open alerts, newest first.
2. In another terminal, poll a feed:
   ```powershell
   $token = (Invoke-RestMethod -Method Post http://localhost:8000/api/v1/auth/login `
     -ContentType "application/json" -Body '{"email":"admin@threatlens.io","password":"Admin123!"}').access_token
   $feed = (Invoke-RestMethod http://localhost:8000/api/v1/feeds -Headers @{ Authorization = "Bearer $token" })[0]
   Invoke-RestMethod -Method Post "http://localhost:8000/api/v1/feeds/$($feed.id)/poll" -Headers @{ Authorization = "Bearer $token" }
   ```
3. The bell in the top bar receives `alert.created` frames over the WebSocket
   (target < 5 s), and the queue refreshes.

## 4. Incident workspace

1. `/incidents` → open “Suspicious C2 beaconing”.
2. Add a timeline note, then click **Generate PDF report** and **Download**.
3. The timeline is append-only: entries can be added but never edited.

## 5. Hunting

1. `/hunting`, search e.g. `http` or a partial IP.
2. Click a type facet chip to filter; select a row.
3. The right column shows the ATT&CK overlay, tags, and the relationship graph.
4. Click **Save as hunt** to persist the query locally.

## 6. API tour (Swagger)

http://localhost:8000/docs → Authorize with the token from `/auth/login`, then try:

- `GET /api/v1/indicators?min_score=60`
- `GET /api/v1/search?q=example`
- `GET /api/v1/export/stix` (STIX 2.1 bundle)
- `GET /api/v1/export/csv`
- `POST /api/v1/reports` with `{"name":"Demo report"}`
- `GET /api/v1/security-events`

## 7. Audit trail

```powershell
docker compose exec postgres psql -U threatlens -d threatlens `
  -c "select action, resource_type, created_at from audit_log order by created_at desc limit 10;"
```

Then try to tamper:

```sql
update audit_log set action = 'tampered' where id = (select id from audit_log limit 1);
-- ERROR: audit_log is append-only: UPDATE is not permitted
```

## 8. Shut down

```powershell
docker compose down       # keep data
docker compose down -v    # wipe everything
```
