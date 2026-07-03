# CLAUDE.md — SalesAI (FastAPI)

This document describes the architecture, conventions, and rules for working in this codebase. Read it before making any changes.

---

## Project Overview

A **Python monolith barebone** built on **FastAPI** with a clean, layered architecture and a CLI for rapid code generation. It is a template/scaffold for spinning up API modules quickly while enforcing strict separation of concerns. It is a **standalone service** — no inter-service communication, no message broker, no distributed cache.

---

## Tech Stack

| Concern        | Technology                                    |
| -------------- | --------------------------------------------- |
| Runtime        | Python ≥ 3.12                                 |
| HTTP Framework | FastAPI + Uvicorn                             |
| Database       | PostgreSQL via SQLAlchemy 2.0 (async/asyncpg) |
| Migrations     | Alembic                                       |
| Validation/DTO | Pydantic v2                                    |
| Config         | pydantic-settings                             |
| Auth           | JWT (PyJWT) + DB match; passwords via passlib/bcrypt |
| Logging        | stdlib `logging` (`log.info` / `log.error`)   |
| CLI            | Typer                                         |

There is intentionally **no Redis, no Kafka, no Firehose, no i18n, and no custom logger** — these were removed during the migration from the old Node/Mongo stack.

---

## Commands

```bash
# Setup
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env

# Database (Postgres via docker-compose)
docker compose up -d postgres
alembic upgrade head            # apply migrations

# Run
uvicorn app.main:app --reload --port 3000

# CLI (code generation & admin)
python -m cli.main g module <ModuleName>        # scaffold a full module
python -m cli.main g user <email> <password> --role admin
python -m cli.main g token <email> --account-id <id> --role user
```

---

## Directory Structure

```
.
├── app/
│   ├── main.py            # FastAPI app factory + entrypoint
│   ├── config.py          # pydantic-settings (env access via `settings`)
│   ├── constant.py        # pagination limits, scopes
│   ├── logging.py         # stdlib logger (`log`)
│   ├── db/session.py      # async engine, session, declarative Base
│   ├── framework/         # base classes: model, dto, repository, service, controller
│   ├── lib/               # response envelope, requester, list_options, security
│   ├── errors/            # HttpError hierarchy
│   ├── middlewares/       # auth dependency, error handlers
│   ├── models/            # SQLAlchemy models (one per module) + registry
│   ├── dtos/              # Pydantic DTOs (one per module)
│   ├── repositories/      # data access (one per module)
│   ├── services/          # business logic (one per module)
│   ├── controllers/       # request handlers (one per module)
│   ├── routers/           # APIRouters (one per module) + registry.py
│   └── modules/auth/      # register + login
├── cli/                   # Typer code-generation CLI + templates
├── alembic/               # migrations
├── docs/
├── .env.example
├── docker-compose.yml
├── Dockerfile
└── pyproject.toml
```

---

## Layered Architecture

Strict **3-layer** flow, dependencies point downward only.

**Golden Rule:** Router → Controller → Service → Repository. Never import upward.

- **Router** — maps HTTP verbs/paths, wires FastAPI dependencies (session + requester), attaches auth.
- **Controller** — parses input, validates the DTO, delegates to the service, shapes the response envelope. **No business logic.**
- **Service** — all business logic and orchestration. Applies private-field stripping.
- **Repository** — all database queries. **No business logic.**
- **DTO** — request shape + validation (Pydantic).
- **Model** — SQLAlchemy table definition.

---

## What is a Module?

A **module** is a self-contained vertical slice. Each is exactly six files, one per layer, named by the module's `snake_case`:

| Layer      | File                              | Class                    |
| ---------- | --------------------------------- | ------------------------ |
| Model      | `app/models/<snake>.py`           | `<Pascal>`               |
| DTO        | `app/dtos/<snake>.py`             | `<Pascal>DTO`            |
| Repository | `app/repositories/<snake>.py`     | `<Pascal>Repository`     |
| Service    | `app/services/<snake>.py`         | `<Pascal>Service`        |
| Controller | `app/controllers/<snake>.py`      | `<Pascal>Controller`     |
| Router     | `app/routers/<snake>.py`          | `router` (APIRouter)     |

Module names are given in **PascalCase** on the CLI (e.g. `ProductVariant`); files use `snake_case` (`product_variant`); the table/route prefix is the snake **plural** (`product_variants`). Singleton instances use `snake_case` (e.g. `product_variant_service`).

---

## Naming Conventions

| Artifact          | Convention        | Example                          |
| ----------------- | ----------------- | -------------------------------- |
| Classes           | PascalCase        | `UserService`, `UserRepository`  |
| Files / modules   | snake_case        | `user_service.py`, `user.py`     |
| Variables / attrs | snake_case        | `user_id`, `account_id`          |
| Constants         | UPPER_SNAKE_CASE  | `PAGINATION_LIMIT`               |
| Tables            | snake plural      | `users`, `accounts`              |

---

## Code Generation CLI

**Always use the CLI to scaffold modules. Never write module boilerplate by hand.** After scaffolding, fill in business logic directly in the generated files. Do not write the structural scaffold (class declarations, singleton instances, router wiring) manually.

```bash
python -m cli.main g module <ModuleNames...>          # full module
python -m cli.main g model|dto|repository|service|controller|router <Names...>
python -m cli.main g remove <ModuleNames...>          # remove a module
# Flags: --force (overwrite) | --skip (skip if exists)
```

Generating a **router** automatically registers it in `app/routers/registry.py`; generating a **model** registers it in `app/models/__init__.py`. Both use marker comments (`# ROUTER-IMPORTS-START` … etc.) — **keep the markers intact.**

After scaffolding a module, create and apply a migration:

```bash
alembic revision --autogenerate -m "add <module>"
alembic upgrade head
```

### Auth helpers

```bash
python -m cli.main g user <email> <password> --role admin   # seed an account, prints a JWT
python -m cli.main g token <email> --account-id <id> --role user
```

The JWT is signed **and** verified locally (HS256, `JWT_SECRET`). It carries `sub` (account id), `email`, `role`. The frontend stores it directly and sends it as `Authorization: Bearer <token>`.

---

## Standard CRUD Endpoints

Every module exposes these standard endpoints (mounted under `/{ROUTE_VERSION}/{APP_SLUG}/{module_plural}`):

| Method | Path            | Action               |
| ------ | --------------- | -------------------- |
| GET    | `/list`         | Paginated list       |
| GET    | `/catalogue`    | Lightweight list     |
| POST   | `/create`       | Create record        |
| GET    | `/view/{id}`    | Single record        |
| PUT    | `/update/{id}`  | Update record        |
| DELETE | `/delete/{id}`  | Soft delete          |
| DELETE | `/destroy/{id}` | Hard delete          |
| PUT    | `/restore/{id}` | Restore soft-deleted |
| PATCH  | `/status/{id}`  | Change status (sample-provided example of a custom endpoint) |

---

## Response Format

All responses use the envelope `{ success, message, data, meta, error }`. Use `ServerResponse.success(...)` / `ServerResponse.error(...)` from `app/lib/response.py`. Never return raw data outside this envelope.

**Messages:** all user-facing strings live in the central catalog `app/messages.py` (`Messages` for success — parametrized by `{module}`; `ErrorMessages` for errors). Edit strings there rather than hardcoding literals in controllers/routers/errors. In controllers use `self._msg(Messages.CREATED)`.

---

## Authentication & Authorization

**File:** `app/middlewares/auth.py`

`Depends(get_requester)` on a route:

1. Extracts the Bearer JWT.
2. Verifies signature + expiry locally (no Redis).
3. Matches the token subject against the `accounts` table (JWT + DB matching).
4. Attaches a `Requester` with the resolved `scope` (the account's `role`).

Use `Depends(require_admin)` to gate a route to admins only.

### Roles / Scopes

**Account and User are the same entity** (`accounts` table). Two roles, hierarchy `admin > user`:

- **admin** — super-admin. Sees and edits records across **all** accounts. No row filter.
- **user** — scoped to their **own account**: the repository filters `account_id == requester.account_id`.

Row-level scoping is applied automatically in `Repository._scope_filter`.

---

## Loose Typing / Schema Strategy

Models are relational but preserve the old schemaless feel:

- Every model inherits from `BaseModel`: UUID `id`, `account_id`, audit columns (`created_at/by`, `updated_at/by`), soft-delete columns (`deleted_at/by`), and a **JSONB `data`** column.
- Declare a **real, typed column** on the model for any field you need to index or query efficiently.
- Any DTO/request field that is **not** a real column is transparently stored inside `data` (JSONB). The repository routes fields automatically and `to_dict()` flattens `data` back to the top level on output.
- DTOs use `extra="allow"`, so clients may send undeclared fields (loose typing), while declared fields are validated strictly.
- **Removing a loose field on update:** send it as `null` (JSON Merge Patch, RFC 7386) — the key is removed from `data` entirely. Loose fields therefore cannot store an explicit `null`; real nullable columns still can.

Search, sort, and equality filters work on both real columns and JSONB fields (type-aware for loose fields).

---

## Environment Variables

Defined and validated in `app/config.py`. Access via `from app.config import settings`.

| Variable              | Default                                                     | Description              |
| --------------------- | ---------------------------------------------------------- | ------------------------ |
| `APP_SLUG`            | salesai                                                    | URL slug                 |
| `ROUTE_VERSION`       | v1                                                         | API version prefix       |
| `DATABASE_URL`        | `postgresql+asyncpg://postgres:postgres@localhost:5432/salesai` | Async Postgres DSN |
| `JWT_SECRET`          | —                                                          | HMAC signing secret (set a long random value) |
| `JWT_EXPIRES_MINUTES` | 1440                                                       | Token lifetime           |

Copy `.env.example` to `.env` for local development.

---

## Soft Delete & Audit Fields

- Soft delete is the default (`delete`). Sets `deleted_at`, `deleted_by`. `destroy` is hard delete. `restore` reverses a soft delete.
- Audit fields (`created_at/by`, `updated_at/by`, `account_id`) are populated from the `Requester` — never set them manually in business code.

---

## System Routes (no auth)

| Method | Path             | Purpose             |
| ------ | ---------------- | ------------------- |
| GET    | `/system/health` | DB connectivity     |
| GET    | `/system/ready`  | Readiness probe     |

---

## Rules for Modification

1. **Never import upward** — dependency flow is Router → Controller → Service → Repository, downward only.
2. **No business logic in controllers** — parse, validate, delegate, respond.
3. **No business logic in repositories** — they only compose queries.
4. **No DB access outside repositories** — all SQLAlchemy access goes through the repository layer.
5. **Always use the CLI to scaffold modules** — never hand-write the structural scaffold.
6. **Follow naming conventions exactly** — the CLI templates and registry markers depend on it.
7. **Export singleton instances** — `<snake>_service`, `<snake>_repository`, `<snake>_controller`.
8. **Use `settings`** for config — never read `os.environ` directly.
9. **Use `log`** from `app.logging` — never `print`.
10. **Do not modify framework base classes** (`app/framework/`, `app/db/`) without understanding the full inheritance chain.
11. **Always attach `Depends(get_requester)`** to routes that require authentication.
12. **Declare real columns only when needed** (indexing/querying); otherwise let loose fields fall into JSONB `data`.
13. **Soft delete is the default** — use `destroy` only when hard deletion is explicitly required.
14. **Respect the response envelope** — always use `ServerResponse`.
15. **After adding/changing a model, generate & apply an Alembic migration.**

---

## Constants

Defined in `app/constant.py`: pagination limit 15 (max 50), scopes `("admin", "user")`. Do not hardcode these elsewhere.

---

## Development Workflow

1. Create a feature branch (`feat/`, `fix/`, `chore/`, `refactor/`, `docs/`).
2. Scaffold with the CLI, fill in business logic layer by layer.
3. Generate + apply migrations.
4. Verify locally, then open a PR.
