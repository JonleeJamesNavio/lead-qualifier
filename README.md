# Lead Qualifier

![CI](https://github.com/JonleeJamesNavio/lead-qualifier/actions/workflows/ci.yml/badge.svg)

A small REST API that validates incoming sales leads, qualifies them with a simple rule, stores them in PostgreSQL, and lets you list and filter them. Built to practice backend engineering: FastAPI, SQLModel, SQL, Alembic migrations, pytest and Docker Compose.

> All example data in this repository is made up. Never commit real lead data or secrets.

## What it does

- `POST /leads/qualify` takes a list of leads, qualifies each one and saves it.
- **Qualified** means the lead has an email **and** a `monthly_bill` of 3000 or more. Otherwise it is **unqualified**.
- `GET /leads` lists saved leads in a stable order. Filter with `?status=qualified`, and page with `limit` (default 100, maximum 500) and `offset`.
- `GET /health` reports that the service is running.

Each lead in a request has these fields:

| Field | Required | Notes |
|---|---|---|
| `name` | yes | 1 to 200 characters |
| `monthly_bill` | yes | A number of 0 or more |
| `email` | no | Trimmed and lowercased; blank counts as no email |
| `source` | no | Which system sent the lead. Lowercase letters, digits, `_`, `.` and `-`. Default `api` |
| `external_id` | no | The lead's id in the sending system, such as a CRM contact id |

## Design decisions

- **Unqualified is not an error.** A lead with a missing email or a low bill is valid data that fails the rule, so it is saved as `unqualified`. Unusable data (a bill of `"abc"` or `-500`, an empty list, more than 100 leads, a bad `source`) is rejected with `422` and nothing is saved.
- **A lead is recognized by its email, or else by its `source` plus `external_id`.** Sending the same lead again updates the existing row instead of creating a duplicate, so retries from automation tools are safe. Unique database indexes back this up. An update that omits the email keeps the email already stored, and the status is decided from that stored email.
- **API key authentication.** `POST /leads/qualify` and `GET /leads` require an `X-API-Key` header. The app refuses to start if no key is configured.
- **Limits.** At most 100 leads per request, length limits on fields, and a capped page size on the list endpoint.
- **Schema changes go through migrations.** The app never creates tables itself. Alembic migrations define the schema, and the container applies pending ones on startup.

## Run it with Docker

```bash
cp .env.example .env
# put real random values in .env:
python -c "import secrets; print(secrets.token_urlsafe(32))"   # LEAD_API_KEY
python -c "import secrets; print(secrets.token_hex(24))"       # POSTGRES_PASSWORD

docker compose up --build -d
```

This starts PostgreSQL and the API. Migrations run automatically when the API container starts. The API listens on `http://127.0.0.1:8000` (your machine only), with interactive docs at `/docs`. The database is not exposed outside the Compose network and its data lives in a Docker volume, so it survives restarts. `docker compose down` keeps the data. `docker compose down -v` deletes it.

To run your own SQL against the database:

```bash
docker compose exec db psql -U leads -d leads
```

## Run it locally

Locally the app uses a SQLite file (`leads.db`) unless `DATABASE_URL` is set.

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1    macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env   # then set LEAD_API_KEY
python -m alembic upgrade head
fastapi dev main.py
```

## Changing the database schema

1. Edit the model in `models.py`.
2. Generate a migration and **read it** before trusting it:
   ```bash
   python -m alembic revision --autogenerate -m "describe the change"
   ```
3. Run the tests, then rebuild with `docker compose up --build -d`. The container applies the new migration on startup.

CI runs `alembic check`, so a model change without a migration fails the build.

## Example request

```bash
curl -X POST http://127.0.0.1:8000/leads/qualify \
  -H "X-API-Key: $LEAD_API_KEY" \
  -H "Content-Type: application/json" \
  -d '[{"name": "Ana", "email": "ana@example.com", "monthly_bill": 3000},
       {"name": "Ben", "monthly_bill": 9000, "source": "ghl", "external_id": "c-100"}]'
```

Ana is returned as `qualified` (email present, bill is 3000). Ben is `unqualified` because he has no email, but sending him again with the same `source` and `external_id` updates his row.

## Tests

```bash
python -m pytest -v
```

By default the tests run on a throwaway in-memory SQLite database with a test key, so they never touch real data or secrets. To run the same suite on PostgreSQL in Docker:

```bash
docker compose -f docker-compose.test.yml -p leads-test run --rm tests
docker compose -f docker-compose.test.yml -p leads-test down
```

CI runs the migrations up, checks them against the models, runs them back down, and then runs the full suite on PostgreSQL.

## Project layout

| Path | Purpose |
|---|---|
| `main.py` | API endpoints, request validation and authentication |
| `models.py` | Database table definitions |
| `migrations/`, `alembic.ini` | Alembic migration history and configuration |
| `tests/` | pytest suite |
| `docker-compose.test.yml` | Throwaway PostgreSQL plus a test runner |
| `run_sql.py` | Read-only helper for running SQL against a local `leads.db` |
| `Dockerfile`, `docker-compose.yml` | API and PostgreSQL containers (the API runs as a non-root user) |
| `.github/workflows/ci.yml` | Continuous integration |
| `.env.example` | Template for required settings |

## Known limitations

- Leads with **neither an email nor an `external_id`** cannot be deduplicated, so sending them twice creates two rows.
- A single shared API key: no per-caller keys, no revocation and no rate limiting. Any caller can also claim any `source`.
- Plain HTTP. Put it behind HTTPS before exposing it beyond localhost.

## Roadmap

- Per-caller API keys with rate limiting
- n8n integration
- LLM-assisted lead scoring
- HTTPS and a live demo