# Authentication

The API uses **stateless JWT authentication**: an access JWT and a refresh JWT stored in `HttpOnly` cookies. There is no `auth_sessions` table and no server-side token store.

## Tokens

| | Access token | Refresh token |
| --- | --- | --- |
| Purpose | Authorize API requests | Obtain a new access token |
| Lifetime | 15 minutes (`ACCESS_TOKEN_TTL_SECONDS = 900`) | 7 days fixed (`REFRESH_TOKEN_TTL_SECONDS = 604800`) |
| Signing secret | `JWT_ACCESS_SECRET` | `JWT_REFRESH_SECRET` (must differ) |
| Algorithm | HS256, pinned explicitly on encode and decode | HS256, pinned explicitly |
| Cookie | `atf_access` | `atf_refresh` |
| Cookie path | `/api/v1` | `/api/v1/auth` |
| Cookie max-age | 900 seconds | 604800 seconds |
| Attributes | `HttpOnly; SameSite=Lax`, plus `Secure` in `prod` | `HttpOnly; SameSite=Lax`, plus `Secure` in `prod` |

The refresh cookie path covers the whole auth router (`/api/v1/auth/*`), so it reaches `/refresh` and `/logout` (and is harmlessly sent to the other `/auth/*` endpoints). It is never sent to `/api/v1/lists*`. The access cookie is sent to every API endpoint.

### JWT claims

Both token types share one claim set:

| Claim | Value |
| --- | --- |
| `sub` | User UUID as a string |
| `typ` | `"access"` or `"refresh"` |
| `jti` | Random UUID; unique per issued token, not stored server-side |
| `iat` | Issued-at Unix timestamp |
| `exp` | Expiry Unix timestamp |

Validation (`app/api/security/tokens.py`):

1. Verify the signature with the secret matching the **expected** token type, using a hard-coded `algorithms=["HS256"]` list.
2. Require `sub`, `typ`, `jti`, `iat`, and `exp`; expiry and issued-at are verified by PyJWT.
3. Reject the token if `typ` does not equal the expected type.
4. Parse `sub` as a UUID.

Because the access and refresh tokens use different secrets, presenting a refresh token as an access cookie fails signature verification before the type check. The explicit `typ` check provides defense in depth. A user deleted from the database is also rejected because every access/refresh request loads the user by `sub`.

No tokens, hashes, or JWTs are stored in the database or in response bodies.

## Flows

### Sign-up — `POST /api/v1/auth/signup`

1. Email is trimmed and lowercased; email format and password length (8–128) are validated.
2. Duplicate email returns `409`, enforced by a pre-check and a unique database constraint for concurrent races.
3. Password is hashed with Argon2id through `pwdlib` (`PasswordHash.recommended()`); the blocking hash runs in a worker thread via `asyncer.asyncify`.
4. Both JWTs are issued with `sub` set to the new user's UUID and set as cookies.
5. Response `201` with the public user object. The user is logged in automatically.

### Login — `POST /api/v1/auth/login`

1. Email is normalized and the user is loaded.
2. If no user exists, the request returns `401 Invalid email or password` immediately. Unknown email and wrong password return the same body, but unknown-email responses are faster because no dummy hash is computed (accepted tradeoff).
3. On a correct password, if `pwdlib` reports updated Argon2 parameters, the new hash is saved.
4. New access and refresh JWTs are issued and set as cookies. Signing in again, or signing in as another account, simply overwrites the browser's cookies. There is no per-device server state.

### Authenticated request

`get_current_user_id` in `app/api/security/cookie_auth.py` reads the `atf_access` cookie, validates the access JWT, confirms the user exists, and returns only the user's UUID through the `ValidUser` dependency alias. Failure at any step is `401 Not authenticated`. List/item route handlers pass that UUID straight to services. `/auth/me` then loads the user via `AuthService.get_current_user(user_id)` and returns its envelope. The database read fetches the user record; it is not a session check.

### Refresh — `POST /api/v1/auth/refresh`

1. Read the `atf_refresh` cookie. If missing → `401`.
2. Verify it as a refresh token using the refresh secret and `typ="refresh"`.
3. Load the user by `sub`.
4. On success, mint a **new access token** (new `jti`, new 15-minute expiry) and set only the `atf_access` cookie. The refresh cookie is left untouched, so the session still ends at its original 7-day expiry (no sliding extension).
5. On any failure, clear both cookies and return `401` (`Session expired. Please log in again.`). `AuthService` writes the cookie deletions to the `Response` and passes their `Set-Cookie` headers through `failure_response(..., extra_headers=...)` so the error response carries them; the global error handler does not handle cookies.

All auth-cookie setting and clearing happens inside `AuthService`, which receives the FastAPI `Response`; route handlers do not touch cookies or tokens.

### Logout — `POST /api/v1/auth/logout`

Clears both cookies using their matching paths and returns `200` with `data: null`. It requires no valid token and is idempotent. Because tokens are stateless, logout does **not** revoke already-issued tokens on the server.

### Current user — `GET /api/v1/auth/me`

Returns the public user object for a valid access cookie; otherwise `401 Not authenticated`.

## Stateless tradeoffs

These are accepted consequences of the stateless choice:

- **Logout is client-side.** The browser loses its cookies immediately, which is what "log out" means in the product. A copied access token remains valid until its `exp` (at most 15 minutes) and a copied refresh token remains valid until its `exp` (at most 7 days after login).
- **No refresh rotation or reuse detection.** Rotating a stateless refresh token would not invalidate the old one, so refresh simply leaves it in place. A stolen refresh token cannot be detected or revoked before expiry.
- **No "log out all devices".** Other browsers keep their own cookies and stay logged in.
- **Session length is fixed per login.** Refresh does not extend the 7-day window. After it ends, the user must sign in again.
- **User deletion invalidates access within the token checks.** Every auth resolution loads the user, so tokens for a removed user stop working. User deletion is not currently an API feature.

If immediate revocation becomes a requirement, the design change is to reintroduce a session/revocation store — not to tweak cookie flags.

## Web client flow

The cookies are `HttpOnly`; the web app must never try to read JWTs from JavaScript. Use a shared API wrapper that always sends credentials and follows this logic:

1. **On app boot:** call `GET /api/v1/auth/me`.
2. **On `401` from a protected request:**
   - If a refresh request is not already in flight, start `POST /api/v1/auth/refresh`; share that single promise across concurrent callers and tabs where possible.
   - On refresh `200`, retry the original request once.
   - On refresh `401`, clear local auth state and route to the login page with a `redirect` parameter.
3. **Never refresh after a `401` from `/auth/login` or `/auth/signup`.** Those are credential errors; show the form message.
4. **A `403` is not an expired session.** It means the request origin was not allowed; keep the user logged in and show a configuration error.
5. **Network failures and `5xx` are not logouts.** Show a retry/unavailable state.
6. **Logout:** call `POST /api/v1/auth/logout`, clear local auth state, and route to login even if the request fails (the browser may still hold cookies; retrying logout is safe).
7. **`404` on a list** means it was deleted or does not belong to the user; remove it from local state and return to the lists view.

Refresh does not rotate the refresh cookie; it only mints a new access token. Two tabs refreshing concurrently are therefore harmless: both calls succeed and both overwrite the access cookie.

## CSRF, CORS, and headers

- Auth relies on ambient cookies, so every unsafe method (`POST`, `PATCH`, `DELETE`, `PUT`) requires an allowed `Origin` (or `Referer` fallback). Requests without one are rejected with `403` before auth, validation, or database work. See [API-CONVENTIONS.md](API-CONVENTIONS.md).
- The API accepts JSON bodies only, which also prevents simple HTML-form CSRF posts.
- CORS uses an explicit `ALLOWED_ORIGINS` allowlist with `Access-Control-Allow-Credentials: true`; wildcards are rejected by settings validation.
- API responses carry `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, `Cross-Origin-Opener-Policy: same-origin`, `Cache-Control: no-store`, and `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'`. Production adds HSTS (`Strict-Transport-Security`).
- HTTPS is required in production. The API itself enforces `Secure` cookies and HTTPS origins in `ENVIRONMENT=prod`; TLS termination is the hosting platform's responsibility.

## Deployment topology for cookies

Cookies are set **host-only** (no `Domain` attribute), with fixed `Path` values. For browser auth to work, the web app and API must be same-site:

### Option A — sibling subdomains

- Web: `https://app.example.com`, API: `https://api.example.com`.
- `ALLOWED_ORIGINS=https://app.example.com`.
- The browser calls the API directly with credentials enabled. Cookies are set for `api.example.com` and sent on API requests. Because both hosts share the registrable domain `example.com`, `SameSite=Lax` cookies are sent on these same-site cross-origin requests. CORS responds with the exact web origin and credentials allowed.

### Option B — same-origin reverse proxy (recommended when custom domains are not available)

- The web app is served at `https://todo.example.com` and reverse-proxies `/api/v1/*` to the API service.
- `ALLOWED_ORIGINS=https://todo.example.com`.
- The browser only talks to `todo.example.com`, so cookies are first-party. The proxy must forward the request `Cookie`, `Origin`, and `Content-Type` headers and return `Set-Cookie` and all response headers unchanged, without rewriting the `/api/v1` path.

### What does not work

Calling the API directly from an **unrelated registrable domain** (for example a web app on `foo.vercel.app` and an API on `foo.onrender.com`) makes the auth cookies third-party. Modern browsers block or partition third-party cookies, so login/refresh cannot be relied on even with `SameSite=None`, CORS headers, and `credentials: "include"`. Use Option A or B instead.

### Production checklist

- Set `ENVIRONMENT=prod`, a PostgreSQL `DATABASE_URL`, strong distinct `JWT_ACCESS_SECRET` and `JWT_REFRESH_SECRET` values, `JWT_ALGORITHM=HS256`, strong `DOCS_USERNAME` / `DOCS_PASSWORD` credentials, and `https://` origins in `ALLOWED_ORIGINS`.
- Run `uv run tortoise migrate` before starting the API.
- Serve only over HTTPS. Secure cookies, HSTS, and HTTPS-origin validation are automatic once `ENVIRONMENT=prod`.
- FastAPI serves `/openapi.json`, `/docs` (Swagger UI), and `/redoc` in every environment, including production, behind HTTP Basic auth using `DOCS_USERNAME` / `DOCS_PASSWORD` (compared with `secrets.compare_digest`). No schema file is committed. Add the API's own `https://` origin to `ALLOWED_ORIGINS` if you want Swagger's "Try it out" unsafe requests from the API host to pass the `Origin` check.
- Do not commit `.env` or production secrets. `.env.template` holds placeholders only, and `prod` rejects placeholder JWT or docs passwords.

## Password storage

- Argon2id via `pwdlib.PasswordHash.recommended()`; hashes are salted and self-describing (`$argon2id$...`).
- Stored only in `users.password_hash`; never returned by any schema or written to logs.
- Passwords are never trimmed or normalized.
- Hashing and verification run through `asyncer.asyncify` so Argon2's CPU/memory cost does not block the event loop.
- Malformed stored hashes fail closed (verification returns false rather than raising).
