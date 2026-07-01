# Hotel Platform API

FastAPI backend. Modular structure, PostgreSQL + SQLAlchemy + Alembic, Pydantic
settings, CORS, structured errors, basic logging. No business tables yet.

## Structure

```
app/
├── main.py              # app factory: CORS, logging, error handlers, /health
├── core/
│   ├── config.py        # Pydantic settings (env-driven)
│   ├── database.py      # SQLAlchemy engine, session, Base, get_db()
│   ├── security.py      # password hashing + JWT helpers (infra only)
│   ├── logging.py       # logging configuration
│   └── errors.py        # structured error envelope + exception handlers
├── api/
│   └── v1/
│       └── router.py    # /api/v1 routes (health now; modules later)
├── models/              # SQLAlchemy models (empty)
├── schemas/             # Pydantic schemas (empty)
├── services/            # business logic (empty)
├── repositories/        # data access (empty)
├── dependencies/        # FastAPI dependencies: auth/scope (empty)
├── modules/             # feature modules land here
└── workers/             # background jobs (empty)
alembic/                 # migration environment (no versions yet)
tests/                   # health + error-envelope smoke tests
```

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Liveness — process is up |
| GET | `/api/v1/health` | Readiness — includes a safe DB connectivity check |

Interactive docs at `/docs` once running.

## Error format

All errors share one envelope:

```json
{ "error": { "code": "http_404", "message": "Not Found", "details": null } }
```

`details` carries field errors for `422` validation failures.

## 1. Install dependencies

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install --upgrade pip
pip install -e ".[dev]"            # app + dev tools (pytest, ruff, mypy)
cp .env.example .env               # then edit and replace all secret placeholders
```

## 2. Run the dev server

```bash
# Start PostgreSQL + Redis first (from repo root):
#   bash scripts/setup.sh        (or: docker compose up -d db redis)

uvicorn app.main:app --reload --port 8000
```

Verify:
```bash
curl http://localhost:8000/health
curl http://localhost:8000/api/v1/health
```

Run tests:
```bash
pytest
```

## 3. Run migrations

No business tables exist yet, so autogenerate currently produces an empty
migration. The commands are:

```bash
# create a migration after adding/altering models
alembic revision --autogenerate -m "describe change"

# apply migrations to the database
alembic upgrade head

# roll back the latest migration
alembic downgrade -1
```

Alembic reads `DATABASE_URL` from your environment via `app.core.config` and
collects table metadata from `app.core.database.Base`. As feature modules add
models, import them in `app/models/__init__.py` so autogenerate sees them.

## Environment variables

Defined in `.env` (see `.env.example`). Key ones:

- `DATABASE_URL`, `REDIS_URL`
- `SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES`
- `FIELD_ENCRYPTION_KEY`, `REGISTRY_HMAC_SECRET` (platform-wide; never commit)
- `QPAY_*`
- `CORS_ORIGINS`, `LOG_LEVEL`, `APP_ENV`, `DEBUG`

Never log or commit secrets. See `../../docs/security.md`.
