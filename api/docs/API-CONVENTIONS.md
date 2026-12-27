# API Conventions

Base URL: `/api/v1` (for example `https://api.example.com/api/v1` locally `http://localhost:8000/api/v1`).

FastAPI generates the machine-readable OpenAPI schema directly from the app and serves it at `/openapi.json` in every environment. Interactive docs are at `/docs` (Swagger UI) and `/redoc`. All three routes require HTTP Basic auth with `DOCS_USERNAME` / `DOCS_PASSWORD`; no generated schema file is committed.

## Requests

- All request bodies are JSON with `Content-Type: application/json`.
- Total request body size is limited to **16 KiB**. Larger requests return `413` in the error envelope.
- Request models reject unknown fields (`extra="forbid"`), so typos do not silently get ignored.
- IDs in URLs are UUIDs. A malformed UUID returns `422`; a well-formed UUID that does not exist (or belongs to another user) returns `404`.
- Text fields are trimmed before validation. Whitespace-only list names and item text are rejected.
- Limits: list name 1–100 characters, item text 1–500 characters, email at most 320 characters, password 8–128 characters on sign-up and 1–128 on login.

## Response envelope

Every successful response has the same shape:

```json
{
  "status": "success",
  "status_code": 201,
  "message": "List created",
  "data": { "...": "..." }
}
```

Every failed response has the same shape:

```json
{
  "status": "failure",
  "status_code": 422,
  "message": "Validation failed",
  "errors": ["name: List name cannot be empty"]
}
```

`status_code` always matches the HTTP status code. `errors` is always a list of strings; it is empty for non-validation failures. `data` is `null` for delete/logout responses.

### Error statuses

| Status | When | Typical `message` |
| --- | --- | --- |
| `401` | Missing, invalid, expired, or wrong-type auth token; wrong login credentials; invalid refresh | `Not authenticated`, `Invalid email or password`, `Session expired. Please log in again.` |
| `403` | Unsafe request without an allowed `Origin`/`Referer` | `Request origin is not allowed` |
| `404` | Missing resource **or a resource owned by another user** | `List not found`, `Item not found` |
| `405` | Known path, unsupported method | `Method Not Allowed` |
| `409` | Sign-up email already exists (case-insensitive) | `An account with this email already exists` |
| `413` | Request body over 16 KiB | `Request body is too large` |
| `422` | Schema validation, malformed JSON, invalid UUID, bad field types | `Validation failed` |
| `500` | Unexpected server failure (details are logged, never returned) | `An unexpected error occurred` |

Wrong password and unknown email return the same `401` body: `{"status":"failure","status_code":401,"message":"Invalid email or password","errors":[]}`.

## Origin, CORS, and CSRF

Every `POST`, `PATCH`, `DELETE`, and `PUT` request must include an `Origin` header whose exact value is in `ALLOWED_ORIGINS`.

- If `Origin` is present, it must match the allowlist. An empty or `null` origin is rejected.
- If `Origin` is absent, the origin derived from `Referer` is checked instead.
- If neither yields an allowed origin, the response is `403` with `{"status":"failure","status_code":403,"message":"Request origin is not allowed","errors":[]}` before authentication, body validation, or any database work.

Browsers send `Origin` automatically on cross-origin and same-origin unsafe fetch requests. Non-browser clients (curl, scripts, tests) must set it explicitly, for example `Origin: http://localhost:3000`.

CORS rules:

- Only origins in `ALLOWED_ORIGINS` are allowed, and `Access-Control-Allow-Credentials: true` is always returned for allowed origins. Wildcards are rejected at configuration time.
- Allowed methods: `GET, POST, PATCH, DELETE, OPTIONS`.
- Allowed request headers: `Content-Type` (plus the CORS-safelisted headers Starlette allows).
- Disallowed preflight requests receive `400` and no `Access-Control-Allow-Origin` header.
- `GET` requests do not require an `Origin` header (authentication still applies where needed).
- The client must send `credentials: "include"` (fetch) or `credentials: "include"` / `withCredentials` equivalent so cookies are stored and sent.

## Authentication endpoints

All cookies are `HttpOnly; SameSite=Lax` and become `Secure` in production. Full token/cookie details and the refresh sequence are in [AUTH.md](AUTH.md).

| Method | Path | Auth | Success | Description |
| --- | --- | --- | --- | --- |
| `POST` | `/auth/signup` | None | `201` | Create account with `{email, password}`, set access + refresh cookies, return user. Auto-logs in. |
| `POST` | `/auth/login` | None | `200` | Verify `{email, password}`, set access + refresh cookies, return user. |
| `POST` | `/auth/refresh` | Refresh cookie | `200` | Issue a new access cookie from the refresh cookie, return user. Does not reissue the refresh cookie. On failure returns `401` and clears both cookies. |
| `POST` | `/auth/logout` | None | `200` | Clear both cookies. Idempotent. No server-side revocation (stateless tokens). |
| `GET` | `/auth/me` | Access cookie | `200` | Return the authenticated user. |

### Sign-up

Request:

```json
{ "email": "alice@example.com", "password": "password123" }
```

Response `201`:

```json
{
  "status": "success",
  "status_code": 201,
  "message": "Account created",
  "data": {
    "id": "149eb579-eba0-4896-86be-4e96488bc431",
    "email": "alice@example.com",
    "created_at": "2026-12-24T14:12:02.154670Z",
    "updated_at": "2026-12-24T14:12:02.166990Z"
  }
}
```

Emails are trimmed and lowercased. Duplicate sign-up returns `409`. Validation errors return `422` with messages such as `email: Email is required` or `password: Password must be at least 8 characters`.

### Login

Request: `{ "email": "alice@example.com", "password": "password123" }`. Response `200` with `message: "Logged in"` and the same user shape. Wrong credentials return `401`.

### Refresh

No body. Requires the `atf_refresh` cookie. On success, only `Set-Cookie: atf_access=...` is returned (plus the user in `data`). The refresh cookie and its original 7-day expiry remain unchanged. Missing/invalid/expired/wrong-type refresh tokens return `401` with `message: "Session expired. Please log in again."` and clear both cookies.

### Logout

No body or auth required. Returns `200`, `data: null`, `message: "Logged out"`, and expires both cookies. Calling it without cookies still returns `200`.

### Me

Returns the user object. A missing, expired, tampered, or wrong-type access token returns `401` with `message: "Not authenticated"`.

### User object

```json
{
  "id": "uuid",
  "email": "alice@example.com",
  "created_at": "2026-12-24T14:12:02.154670Z",
  "updated_at": "2026-12-24T14:12:02.166990Z"
}
```

Password hashes and tokens are never included in response data.

## List and item endpoints

All routes below require a valid access cookie. Without one they return `401`. Every lookup is scoped to the authenticated user.

| Method | Path | Body | Success | Notes |
| --- | --- | --- | --- | --- |
| `GET` | `/lists` | — | `200` | All of the user's lists, newest first, each with counts. `data` is an array. |
| `POST` | `/lists` | `{ "name": "Groceries" }` | `201` | Creates an empty list. `data` is a list summary. |
| `GET` | `/lists/{list_id}` | — | `200` | List summary plus ordered `items`. |
| `PATCH` | `/lists/{list_id}` | `{ "name": "New name" }` | `200` | Renames the list; items and counts are preserved. |
| `DELETE` | `/lists/{list_id}` | — | `200` | Deletes the list and all of its items in one transaction. `data` is `null`. |
| `POST` | `/lists/{list_id}/items` | `{ "text": "Buy milk" }` | `201` | Adds an open item. `data` is the item. |
| `PATCH` | `/lists/{list_id}/items/{item_id}` | `{ "text"?: ..., "is_done"?: ... }` | `200` | Edit text and/or toggle done. At least one of the two fields is required. |
| `DELETE` | `/lists/{list_id}/items/{item_id}` | — | `200` | Deletes the item. `data` is `null`. |

### List summary

```json
{
  "id": "19b9f110-58c3-4a3f-a4a5-76abad242ed8",
  "name": "Groceries",
  "open_item_count": 2,
  "item_count": 3,
  "created_at": "2026-12-24T14:12:02.207897Z",
  "updated_at": "2026-12-24T14:12:02.207909Z"
}
```

- `open_item_count` counts items with `is_done = false`.
- `item_count` counts all items in the list.
- Counts are never accepted from clients; they are computed from stored items.
- Deleting the last item leaves the list in place with zero counts. Deleting a list is the way to remove it.

### List detail

`GET /lists/{list_id}` returns the summary fields plus:

```json
{
  "items": [
    {
      "id": "916571ed-4a7b-4fc8-bdfa-0c9ad46ea3a3",
      "text": "Buy milk",
      "is_done": false,
      "created_at": "2026-12-24T14:12:02.226771Z",
      "updated_at": "2026-12-24T14:12:02.226782Z"
    }
  ]
}
```

**Ordering:** open items come first, then done items; within each group, oldest-created first (`created_at` ascending, then `id` as a tiebreaker). Toggling an item done moves it into the done group; toggling it back returns it according to its original creation time.

### Item updates

`PATCH /lists/{list_id}/items/{item_id}`:

- `{"text": "Buy oat milk"}` changes only the text.
- `{"is_done": true}` or `{"is_done": false}` changes only completion state.
- `{"text": "Buy oat milk", "is_done": true}` changes both.
- `{}`, `{"text": null}`, or `{"is_done": null}` is rejected with `422` (`Provide at least one of text or is_done`).
- `is_done` is strict JSON boolean; `"true"` and `1` are rejected with `422`.
- Unknown fields are rejected with `422`.

### Ownership and 404s

Every list query filters by `user_id = current_user.id`; every item query first resolves an owned list and then filters by that list. Therefore:

- Another user's list ID returns `404 List not found` for get, rename, delete, and add-item.
- Another user's item ID returns `404 Item not found` for update/delete, including when paired with the attacker's own list ID.
- Responses never reveal whether a foreign ID exists or what its contents are.
- List deletion is a hard delete and removes child items in the same transaction.

## Frontend integration checklist

1. Call every request with credentials enabled (`credentials: "include"`).
2. Send JSON bodies with `Content-Type: application/json`.
3. Call `GET /auth/me` on boot. On `401`, call `POST /auth/refresh` once, then retry the original request once. If refresh fails, clear local auth state and route to login. See [AUTH.md](AUTH.md) for the full sequence.
4. Do not attempt refresh after a failed login or sign-up `401`; show the form error instead.
5. Treat `403`, network failures, and `5xx` as request errors, not as logout.
6. After item add/update/delete, either refetch list/detail data or mirror the ordering and count rules above locally.
7. The delete-list confirmation dialog is a web-side step; the API deletes as soon as it receives an authenticated, origin-valid `DELETE`.
8. Handle `404` on a list by removing it from local state and returning to the lists view.

## OpenAPI

FastAPI serves the generated schema at `/openapi.json` and Swagger UI at `/docs` in local, test, and production environments. They require HTTP Basic credentials (`DOCS_USERNAME` / `DOCS_PASSWORD`), for example:

```bash
curl -u "$DOCS_USERNAME:$DOCS_PASSWORD" http://localhost:8000/openapi.json
```

The schema includes every route, request/response schema, error envelope reference, and cookie parameter for refresh. It updates automatically with the route definitions and `response_model` declarations; there is no export or drift-check step.
