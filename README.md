# SalesAI — FastAPI Service Barebone

A standalone **FastAPI** monolith scaffold: layered architecture (Router → Controller → Service → Repository), PostgreSQL via async SQLAlchemy, JWT auth, loose-typing via JSONB, and a Typer CLI that generates full modules.

> Migrated from a Node.js/Fastify + MongoDB barebone. Redis, Kafka, Firehose, i18n, and the custom logger were removed; the layered design, CLI module scaffolding, standard CRUD, response envelope, and soft-delete/audit conventions are preserved.

## Tech stack

Python ≥ 3.12 · FastAPI + Uvicorn · SQLAlchemy 2.0 (async/asyncpg) · Alembic · Pydantic v2 · pydantic-settings · PyJWT + passlib/bcrypt · Typer.

## Quick start (local Postgres via Docker)

```bash
# 1. Environment
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env          # set DATABASE_URL + a real JWT_SECRET (>= 32 chars)

# 2. Database
docker compose up -d postgres
alembic upgrade head

# 3. Seed an admin (writes to DB, prints a JWT)
python -m cli.main g user admin@example.com secret123 --role admin

# 4. Run — Swagger UI at http://localhost:3000/docs
uvicorn app.main:app --reload --port 3000
```

## Using a remote Postgres (e.g. Neon)

Neon gives a connection string like `postgresql://user:pass@ep-xxx.neon.tech/db?sslmode=require`. Adapt it for the async driver:

1. Change scheme `postgresql://` → **`postgresql+asyncpg://`**
2. **Remove `?sslmode=require`** — asyncpg negotiates SSL automatically (Neon requires it).

```bash
# .env
DATABASE_URL=postgresql+asyncpg://user:pass@ep-xxx.neon.tech/salesai
```

Then `alembic upgrade head` and run as above. No Docker needed. `pool_pre_ping` is enabled, so Neon's idle auto-suspend is handled transparently (first request after idle wakes the compute).

## Configuration

All config lives in [`app/config.py`](app/config.py) (pydantic-settings), read from `.env`. Access via `from app.config import settings`. Key vars:

| Variable | Default | Notes |
| --- | --- | --- |
| `APP_SLUG` | `salesai` | URL slug → routes under `/v1/salesai/...` |
| `ROUTE_VERSION` | `v1` | API version prefix |
| `DATABASE_URL` | local Postgres DSN | **async form** (`postgresql+asyncpg://…`) |
| `JWT_SECRET` | — | HMAC secret, set a long random value |
| `JWT_EXPIRES_MINUTES` | `1440` | token lifetime |

## Auth model

- **Account == User**: one `accounts` table; a person is one account.
- Two roles, `admin > user`: **admin** = super-admin (sees/edits all accounts' data), **user** = scoped to its own `account_id`.
- JWT is signed **and** verified locally (HS256), then matched against the DB — no Redis. The frontend stores the token and sends `Authorization: Bearer <token>`.

```bash
# register / login (public)
curl -X POST localhost:3000/v1/salesai/auth/register \
  -H 'content-type: application/json' -d '{"email":"u@x.com","password":"secret1"}'
curl -X POST localhost:3000/v1/salesai/auth/login \
  -H 'content-type: application/json' -d '{"email":"u@x.com","password":"secret1"}'
# -> { data: { token, account } }
```

## Standard endpoints

Every module is mounted at `/{ROUTE_VERSION}/{APP_SLUG}/{module_plural}` with:

| Method | Path | Action |
| --- | --- | --- |
| GET | `/list` | paginated list |
| GET | `/catalogue` | lightweight list (status=1) |
| POST | `/create` | create (returns **201**) |
| GET | `/view/{id}` | single record |
| PUT | `/update/{id}` | partial update |
| DELETE | `/delete/{id}` | soft delete |
| DELETE | `/destroy/{id}` | hard delete |
| PUT | `/restore/{id}` | restore soft-deleted |
| PATCH | `/status/{id}` | sample custom endpoint |

**List query params:** `page`, `limit`, `search`, `sort`, `sort_order` (`asc|desc`), `select` (comma-separated), `filter` (JSON, e.g. `{"status":1}`). Search/sort/filter work on both real columns and loose JSONB fields (type-aware).

## Loose typing (JSONB)

Every model has real audit columns + a JSONB `data` column. Any field not declared as a real column — whether in the DTO or sent ad-hoc by the client — is stored in `data` and flattened back to the top level on output (the schemaless feel of the old Mongo docs).

- **Declare a real column** only when you need to index/query/sort it efficiently → requires a migration.
- **Everything else** → lands in JSONB automatically → **no migration needed**.
- **Removing a loose field on update:** send it as `null` (JSON Merge Patch) — the key is removed entirely. (Trade-off: loose fields can't store an explicit `null`; real nullable columns still can.)

## Response envelope

All responses use `{ success, message, data, meta, error }` via `ServerResponse` ([`app/lib/response.py`](app/lib/response.py)). User-facing strings live in a single catalog, [`app/messages.py`](app/messages.py) (`Messages` for success, `ErrorMessages` for errors) — edit there instead of scattering literals.

## Creating a new module

```bash
python -m cli.main g module Product     # generates 6 layers + wires router/model registries
# edit app/models/product.py  -> real columns you want indexed/queried
# edit app/dtos/product.py     -> validation + search_fields / catalogue_fields
alembic revision --autogenerate -m "add product"
alembic upgrade head
```

| Layer | File | Add |
| --- | --- | --- |
| Model | `app/models/<snake>.py` | real, indexable columns |
| DTO | `app/dtos/<snake>.py` | fields + validation, `search_fields`, `catalogue_fields` |
| Repository | `app/repositories/<snake>.py` | custom queries beyond base CRUD |
| Service | `app/services/<snake>.py` | domain logic / orchestration |
| Controller | `app/controllers/<snake>.py` | non-standard endpoints only |
| Router | `app/routers/<snake>.py` | append non-standard endpoints |

Remove a module: `python -m cli.main g remove Product`. **Note:** deleting a module and running `alembic revision --autogenerate` + `upgrade head` will **DROP its table and data** — review the generated migration before applying.

## Migrations

Alembic diffs your SQLAlchemy models (all imported in `app/models/__init__.py`) against the live DB.

```bash
alembic revision --autogenerate -m "message"   # generate
alembic upgrade head                            # apply
alembic downgrade -1                            # roll back one
```

The DB schema follows the **model**, not the DTO — editing a DTO alone never changes the DB. Real-column changes need a migration; loose JSONB fields never do.

## Tests

```bash
PYTHONPATH=. python -m pytest tests/ -q
```

The suite runs against a throwaway SQLite DB (auto-created/dropped per test — never touches your Postgres) and covers auth, full CRUD, search/sort/filter/pagination, scope isolation, soft-delete/restore/destroy, loose-field typing, null-key removal, partial-update semantics, and the custom status endpoint.

> Note: local SQLite `ILIKE` is case-sensitive; on Postgres/Neon search is case-insensitive as intended.

## Project layout

```
app/
  main.py         FastAPI app factory + lifespan (disposes DB pool on shutdown)
  config.py       pydantic-settings
  constant.py     pagination limits, scopes
  logging.py      stdlib logger (`log`)
  messages.py     central message catalog
  db/session.py   async engine, session, Base
  framework/      base classes: model, dto, repository, service, controller
  lib/            response, requester, list_options, security
  errors/         HttpError hierarchy
  middlewares/    auth dependency, error handlers
  models/ dtos/ repositories/ services/ controllers/ routers/   per-module layers
  modules/auth/   register + login
cli/              Typer generators + templates
alembic/          migrations
tests/            pytest suite
```

See [CLAUDE.md](CLAUDE.md) for full conventions and rules.
