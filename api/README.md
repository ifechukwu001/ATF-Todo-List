# ATF To-Do API

FastAPI and PostgreSQL backend for the ATF to-do list app: stateless cookie-based JWT authentication, per-user lists and items, and strict owner-scoped access.

This directory contains the **API only**. The web client is maintained separately in the same monorepo; hosting and deployment are not configured yet.

## Stack

| Concern | Choice |
| --- | --- |
| Runtime | Python 3.14, FastAPI, FastAPI CLI |
| ORM and database | Tortoise ORM 1.2 with `asyncpg`, built-in Tortoise migrations, PostgreSQL 17 |
| Configuration | `pydantic-settings` (`EnvSettings`, `SecretStr`, `Literal["HS256"]`) |
| Authentication | Stateless JWT access and refresh tokens in `HttpOnly` cookies, PyJWT HS256 |
| Passwords | `pwdlib` Argon2id, blocking work offloaded with Asyncer `asyncify` |
| Tooling | `uv`, Ruff (including FastAPI `FA` rules), Pyright (`strict`), pytest, HTTPX, pytest-cov, `just` |

## Quick start

Prerequisites: [`uv`](https://docs.astral.sh/uv/), a PostgreSQL database, and [`just`](https://just.systems/) for the command shortcuts.

1. From the repository root, enter the API directory and sync dependencies:

   ```bash
   cd api
   uv sync --locked
   ```

2. Create your local environment file from the template:

   ```bash
   cp .env.template .env
   # PowerShell: Copy-Item .env.template .env
   ```

3. Generate secrets and set the API docs login in `.env`:

   ```bash
   uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

   Run it for the two different JWT secrets and set `JWT_ACCESS_SECRET` and `JWT_REFRESH_SECRET`. Set `DOCS_USERNAME` and a generated `DOCS_PASSWORD` for the HTTP Basic login protecting `/docs`, `/redoc`, and `/openapi.json`. Replace the placeholder values; `JWT_ALGORITHM` stays `HS256`. `.env` is git-ignored.

4. Point `DATABASE_URL` in `.env` at a running PostgreSQL database (using the `asyncpg://` scheme), then apply migrations:

   ```bash
   uv run tortoise migrate
   ```

5. Start the development server:

   ```bash
   uv run fastapi dev
   ```

   API: `http://localhost:8000` · Swagger UI: `http://localhost:8000/docs` · OpenAPI JSON: `http://localhost:8000/openapi.json`

   The browser prompts for the `DOCS_USERNAME` / `DOCS_PASSWORD` HTTP Basic credentials before loading `/docs`, `/redoc`, or `/openapi.json`.

6. Optional: create an account in Swagger or from the web app. There is intentionally no seed script; the team creates the judge/demo account separately.

Local browser requests need an allowed `Origin`. The template allows the web app on `http://localhost:3000` and the API docs on `http://localhost:8000` and `http://127.0.0.1:8000`. Open Swagger at `http://localhost:8000/docs` (after passing the Basic-auth prompt) so its "Try it out" requests are accepted.

## Commands

| Command | What it does |
| --- | --- |
| `just install` | `uv sync --locked` |
| `just run` | `uv run fastapi dev` |
| `just migrate` | Apply pending migrations to the database configured by `DATABASE_URL` |
| `just makemigrations` | Generate a new migration after model changes |
| `just test` | Run unit tests |
| `just coverage` | Run unit tests with coverage and write `coverage.xml` |
| `just lint` / `just lint-fix` | Check / apply safe Ruff fixes |
| `just format` / `just format-check` | Format / verify formatting |
| `just typecheck` | Run Pyright in strict mode |
| `just check` | Lint, format check, and typecheck |

Every recipe maps to a plain command in the [justfile](justfile) if you prefer running commands directly. Run `just` with no arguments to list recipes.

## Environment variables

| Variable | Required | Notes |
| --- | --- | --- |
| `ENVIRONMENT` | Yes | `local`, `test`, or `prod`. |
| `DATABASE_URL` | Yes | Must use the `asyncpg://` scheme and include a host and database name. URL-encode special characters in passwords. |
| `JWT_ALGORITHM` | No | Only `HS256` is accepted; defaults to `HS256`. |
| `JWT_ACCESS_SECRET` | Yes | At least 32 characters. Signs 15-minute access tokens. |
| `JWT_REFRESH_SECRET` | Yes | At least 32 characters and different from the access secret. Signs 7-day refresh tokens. |
| `DOCS_USERNAME` | Yes | Non-empty HTTP Basic username for `/docs`, `/redoc`, and `/openapi.json`. |
| `DOCS_PASSWORD` | Yes | Non-empty HTTP Basic password for the same docs routes. |
| `ALLOWED_ORIGINS` | Yes | Comma-separated explicit origins, no wildcard, path, query, or credentials. Browser requests send one of these values in `Origin`. |

Environment variables override `.env`. Tests force their own values, so your `.env` cannot point tests at your development database.

Derived behavior:

- `prod`: cookies gain `Secure`, HSTS is sent, `ALLOWED_ORIGINS` must use `https://`, and JWT/docs secrets containing placeholder text are rejected.
- `local` and `test`: cookies are not `Secure`, so plain HTTP development works.
- FastAPI generates and serves `/openapi.json`, `/docs` (Swagger UI), and `/redoc` in every environment, always behind HTTP Basic auth (`DOCS_USERNAME` / `DOCS_PASSWORD`); no generated OpenAPI file is committed.
- Because Swagger is served from the API origin, include the API's own `https://` origin in `prod` `ALLOWED_ORIGINS` if you want its "Try it out" unsafe requests to pass the `Origin` check.

## Migrations

Tortoise ORM's built-in migration CLI is used; Aerich is not needed.

```bash
uv run tortoise makemigrations --name describe_the_change   # after editing app/models/
uv run tortoise migrate
uv run tortoise history
```

The CLI reads `[tool.tortoise]` from `pyproject.toml`, which points at `app.db.config.TORTOISE_ORM`. Migrations live in `app/migrations/`. Production never uses `generate_schemas()`; it runs `tortoise migrate` before serving traffic.

## Tests

| Tier | Location | Needs database? | Command |
| --- | --- | --- | --- |
| Unit | `tests/unit/` | No | `just test` |
| Coverage | `tests/unit/` | No | `just coverage` |

Unit tests cover password/JWT helpers, `EnvSettings` validation, response helpers, docs Basic auth, and app/OpenAPI assembly. Run `uv run pytest` directly if you do not use `just`. There is no database-backed end-to-end suite; the full API can be exercised against your configured PostgreSQL instance through `/docs`.

Pyright runs in `strict` mode over `app/` and `tests/`; `app/models` and `app/migrations` are excluded because Tortoise's dynamic field descriptors and migration DSL do not type-check cleanly. Test files keep strict checking but disable the unknown-type and untyped-fixture diagnostics that come from pytest fixtures and `response.json()` payloads.

## API overview

- Base path: `/api/v1`
- Auto-generated schema and docs: `/openapi.json`, `/docs`, `/redoc`, protected by HTTP Basic auth (`DOCS_USERNAME` / `DOCS_PASSWORD`)
- Request and response bodies are JSON. Requests over 16 KiB are rejected with a `413` envelope.
- Every success uses `{ "status": "success", "status_code", "message", "data" }`; every failure uses `{ "status": "failure", "status_code", "message", "errors" }`.
- Unsafe methods (`POST`, `PATCH`, `DELETE`) require an allowed `Origin` header (or `Referer` fallback); non-browser clients such as curl must send it.
- Auth: `POST /auth/signup`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`. Sign-up logs the user in automatically.
- Lists: `GET|POST /lists`, `GET|PATCH|DELETE /lists/{list_id}`.
- Items: `POST /lists/{list_id}/items`, `PATCH|DELETE /lists/{list_id}/items/{item_id}`.
- Lists include `open_item_count` and `item_count`. List detail orders open items before done items, each oldest first.
- Another user's list or item always returns `404`, the same as a missing resource.

Full request/response details are in [docs/API-CONVENTIONS.md](docs/API-CONVENTIONS.md), auth behavior in [docs/AUTH.md](docs/AUTH.md), and the database schema in [docs/DATA-MODEL.md](docs/DATA-MODEL.md). The machine-readable contract is served live by FastAPI at `/openapi.json`.

## Stateless auth and deployment constraint

Tokens are self-contained JWTs; there is no session table. Logout clears the browser's cookies, but a copied access token stays valid until its 15-minute expiry and a copied refresh token until its 7-day expiry. There is no refresh-token rotation, reuse detection, or "log out all devices". See [docs/AUTH.md](docs/AUTH.md) for the full tradeoffs and the web integration sequence.

The web app and API must be same-site for cookies to work reliably in browsers:

- either deploy them on sibling subdomains of one registrable domain, such as `app.example.com` and `api.example.com`, with the web origin in `ALLOWED_ORIGINS`;
- or serve the web app and reverse-proxy `/api/v1/*` to the API from the same origin, forwarding `Cookie`, `Set-Cookie`, and `Origin` unchanged.

Calling the API directly from an unrelated domain (for example `foo.vercel.app` to `foo.onrender.com`) will hit third-party cookie blocking.

## Project layout

```text
api/
  app/
    main.py                  app factory, lifespan, middleware, router wiring
    settings.py              EnvSettings configuration and validation
    constants.py             token TTLs, cookie names, limits
    errors.py                APIError and failure payload helper
    error_handlers.py        domain, validation, HTTP, and 500 handlers
    enums.py                 Environment and TokenType
    api/
      routers/               APIRouter wiring and route handlers for auth and lists
      security/              cookie_auth (ValidUser), password hashing, JWT helpers
      dependencies.py        EnvSettings/service/path dependency aliases
      openapi.py             shared error response specs
    services/
      responses.py           success_response(...) dict builder and failure_response(...) raiser
      auth/                  accounts, tokens, auth cookies; returns envelope dicts
      lists/                 owner-scoped list and item logic; returns envelope dicts
    models/                  User, TodoList, Item
    db/config.py             Tortoise config shared with the migration CLI
    migrations/              Tortoise migrations
    middlewares/
      docs_auth.py           HTTP Basic auth for docs and the OpenAPI schema
      security.py            Origin checks, security headers, 16 KiB body limit
    schemas/                 Pydantic request, response data, and envelope models
  docs/                      API conventions, auth, data model
  tests/unit/                unit tests (no database required)
  .env.template              configuration template (no real secrets)
  pyproject.toml, uv.lock    dependencies and tool configuration
  justfile                   command shortcuts
```

## Router/service boundary

- Route handlers live in `app/api/routers/` next to their routers. They parse validated request schemas into usable values (`str(payload.email)`, `payload.name`, `current_user_id`) and pass them to a service. Request models are never passed into services, handlers do not wrap responses or touch cookies, and business rules stay out of routers.
- Services accept plain usable values and return plain envelope dicts built with `success_response(...)` from `app/services/responses.py`. Routes declare `response_model=SuccessResponse[...]`, so FastAPI serializes the dict with the Pydantic schema.
- `AuthService` owns token issuance and auth-cookie setting/clearing. It receives the injected `Response`; on a failed refresh it clears both cookies on that response and passes their `Set-Cookie` headers as `extra_headers` to `failure_response(...)`.
- Services never raise `APIError` or `SuccessResponse` directly. Failures call `failure_response(status_code, message, errors?, extra_headers?)`, a `Never`-returning helper in `app/services/responses.py` that raises `APIError`. The global handler renders the failure envelope and appends any repeated `extra_headers` (such as two cookie-clearing `Set-Cookie` headers).
- The auth dependency `ValidUser` (in `app/api/security/cookie_auth.py`) returns only the user's `UUID` from `AuthService.authenticate_access(token)`. `/auth/me` calls `AuthService.get_current_user(user_id)` to get its envelope dict; list/item handlers pass the UUID straight to services.
- `app/schemas/common.py` holds only the Pydantic envelope models (`SuccessResponse`, `ErrorResponse`). Response data schemas (`UserData`, `ListSummary`, `ListDetail`, `ItemData`) are defined once under `app/schemas/responses/` and used by services inside the envelope dict; FastAPI validates and serializes them against the route schemas.
- `DocsAuthMiddleware` protects `/docs`, `/redoc`, `/openapi.json`, and `/docs/*` with HTTP Basic auth using `secrets.compare_digest` in every environment; `/api/v1/*` is unaffected.
- The retained top-level `status` field in success/failure envelopes is a project-specific exception to the shared default that omits it.

## Known limitations and deliberate scope

- Stateless tokens cannot be revoked server-side before expiry; this is the accepted tradeoff of the stateless auth choice.
- Login does not do a dummy password hash when the email is unknown, so unknown-email failures return faster than wrong-password failures. The response body is still the same generic `401`.
- No rate limiting or account lockout yet. Add it at the proxy/platform layer or as a follow-up before public launch if needed.
- No password reset, email verification, OAuth/social login, list sharing, item due dates, reordering, or filters — none are required for the core brief.
- No seed/demo-account script is included by request.
- No CI workflow or database-backed end-to-end test suite is included; quality gates run locally with `just check` and `just test`.
- Hosting, production secrets, the production database, and the live test account are deferred until deployment.
