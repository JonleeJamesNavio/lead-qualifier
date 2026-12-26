# Lead Qualifier

A small REST API that validates incoming sales leads, qualifies them with a simple rule, stores them, and lets you list and filter them. Built to practice backend engineering: FastAPI, SQLModel, SQL, pytest and Docker.

> All example data in this repository is made up. Never commit real lead data or secrets.

## What it does

- `POST /leads/qualify` takes a list of leads (`name`, `email`, `monthly_bill`), qualifies each one and saves it.
- **Qualified** means the lead has an email **and** a `monthly_bill` of 3000 or more. Otherwise it is **unqualified**.
- `GET /leads?status=qualified` lists saved leads, optionally filtered by status.
- `GET /health` reports that the service is running.

## Design decisions

- **Unqualified is not an error.** A lead with a missing email or a low bill is valid data that fails the rule, so it is saved as `unqualified`. Unusable data (a bill of `"abc"` or `-500`, an empty list, more than 100 leads) is rejected with `422` and nothing is saved.
- **Email identifies a lead.** Emails are trimmed and lowercased. Sending the same email again updates the existing lead instead of creating a duplicate, so retries from automation tools are safe. A unique database constraint backs this up.
- **API key authentication.** `POST /leads/qualify` and `GET /leads` require an `X-API-Key` header. The app refuses to start if no key is configured.
- **Limits.** At most 100 leads per request, and length limits on names and emails.

## Run it with Docker

```bash
cp .env.example .env
# put a real random key in .env, for example:
python -c "import secrets; print(secrets.token_urlsafe(32))"

docker compose up --build -d
```

The API listens on `http://127.0.0.1:8000` (your machine only). Interactive docs are at `/docs`. The database lives in a Docker volume, so it survives restarts. `docker compose down` keeps the data. `docker compose down -v` deletes it.

## Run it locally

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env   # then set LEAD_API_KEY
fastapi dev main.py
```

## Example request

```bash
curl -X POST http://127.0.0.1:8000/leads/qualify \
  -H "X-API-Key: $LEAD_API_KEY" \
  -H "Content-Type: application/json" \
  -d '[{"name": "Ana", "email": "ana@example.com", "monthly_bill": 3000},
       {"name": "Ben", "monthly_bill": 9000}]'
```

Ana is returned as `qualified` (email present, bill is 3000). Ben is `unqualified` because he has no email.

## Tests

```bash
python -m pytest -v
```

The suite covers authentication, the qualification rule (including the 3000 boundary), validation errors, the batch limit, deduplication and status filtering. Tests use a throwaway in-memory database and a test key, so they never touch real data or secrets.

## Project layout

| Path | Purpose |
|---|---|
| `main.py` | API, models and database access |
| `tests/` | pytest suite |
| `run_sql.py` | Read-only helper for running hand-written SQL against `leads.db` |
| `Dockerfile`, `docker-compose.yml` | Container setup (runs as a non-root user) |
| `.env.example` | Template for required settings |

## Known limitations

- Leads **without an email** cannot be deduplicated, so sending them twice creates two rows.
- A single shared API key: no per-user keys and no rate limiting per caller.
- Plain HTTP. Put it behind HTTPS before exposing it beyond localhost.
- SQLite has no migration tooling yet. Changing the schema means recreating the database.

## Roadmap

- PostgreSQL instead of SQLite, with migrations
- LLM-assisted lead scoring
- n8n integration
- Live demo