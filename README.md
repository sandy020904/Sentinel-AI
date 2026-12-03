# Sentinel AI

Sentinel AI is a centralized security monitoring platform for multiple protected web applications. The backend supports administrator authentication, application registration, API key management, and connector verification.

## Windows PowerShell setup

Run the commands from the repository root. The virtual environment uses Python 3.11.

```powershell
Set-Location 'C:\Users\kotha\OneDrive\Desktop\Sentinel'
if (-not (Test-Path '.\.venv\Scripts\python.exe')) { py -3.11 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r .\sentinel_backend\requirements.txt
```

Configuration defaults work locally. Copy `.env.example` to `.env` to customize settings. Environment variables take precedence over values in `.env`. By default, SQLite stores its database in `sentinel.db` at the repository root. Relative paths in a custom database URL resolve from the process working directory.

## Configure administrator authentication

Generate a fresh signing secret for the current PowerShell session, apply the migrations, and create an administrator interactively.

```powershell
$env:SENTINEL_JWT_SECRET = (& .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))").Trim()
.\.venv\Scripts\python.exe -m alembic -c .\sentinel_backend\alembic.ini upgrade head
.\.venv\Scripts\python.exe -m alembic -c .\sentinel_backend\alembic.ini current
.\.venv\Scripts\python.exe -m sentinel_backend.app.create_admin admin
```

Start Uvicorn from the same session, or configure a persistent secret in the local ignored `.env` or a deployment secret store. Use at least 32 bytes of randomly generated secret material. Changing the secret invalidates existing administrator tokens. `SENTINEL_ACCESS_TOKEN_MINUTES` defaults to 30 and accepts 1 through 1440. Without a signing secret, administrator login returns HTTP 503. The CLI prompts twice with hidden input and requires a password of 12 to 1024 characters.

Run `upgrade head` after pulling schema changes. The same command initializes a fresh SQLite file and upgrades an existing Module 1 database. Alembic owns schema creation. Check the active revision with `current` and model drift with `check` using the same configuration.

## Start the backend

```powershell
.\.venv\Scripts\python.exe -m uvicorn sentinel_backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

| URL | Purpose |
| --- | --- |
| http://127.0.0.1:8000/ | Service metadata |
| http://127.0.0.1:8000/api/v1/health | Live SQLite query with HTTP 503 when the database is unavailable |
| http://127.0.0.1:8000/docs | Swagger UI |
| http://127.0.0.1:8000/redoc | ReDoc |
| http://127.0.0.1:8000/openapi.json | OpenAPI schema |

## Administrator and connector API

All paths below start with `/api/v1`.

| Method and path | Authentication | Purpose |
| --- | --- | --- |
| `POST /auth/login` | Username and password in JSON | Issue an administrator access token |
| `GET /auth/me` | Administrator bearer token | Read the signed-in administrator profile |
| `POST /applications` | Administrator bearer token | Register an active application |
| `GET /applications` | Administrator bearer token | List applications with `offset` and `limit` |
| `GET /applications/{application_id}` | Administrator bearer token | Read application details |
| `PATCH /applications/{application_id}` | Administrator bearer token | Edit name, URL, or description |
| `POST /applications/{application_id}/activate` | Administrator bearer token | Enable connector authentication |
| `POST /applications/{application_id}/deactivate` | Administrator bearer token | Disable connector authentication |
| `POST /applications/{application_id}/keys` | Administrator bearer token | Issue an application key with optional description and expiration |
| `GET /applications/{application_id}/keys` | Administrator bearer token | List key metadata |
| `POST /applications/{application_id}/keys/{key_id}/rotate` | Administrator bearer token | Atomically issue a replacement and revoke the old key |
| `POST /applications/{application_id}/keys/{key_id}/revoke` | Administrator bearer token | Revoke a key |
| `GET /connector/verify` | `X-API-Key` header | Verify the application identity and update connection timestamps |

Application URLs accept HTTP and HTTPS, including localhost and private IP hosts. Registration stores the URL without contacting it. Key creation accepts an optional timezone-aware future `expires_at` timestamp, for example an ISO 8601 timestamp with a `Z` suffix. Rotation retains the original description and expiration. An expired or revoked key requires a new issuance. Revoking a previously revoked key returns its existing metadata.

### Test in Swagger UI

1. Open `http://127.0.0.1:8000/docs`. Execute `POST /api/v1/auth/login` with your administrator username and password.
2. Click **Authorize** and paste the `access_token` into **AdministratorBearer**. Execute `GET /api/v1/auth/me`.
3. Register an application with a name and a URL such as `http://localhost:9000`. Copy its returned `id`.
4. Execute the key creation endpoint with that application ID. Use `{}` for the default key settings. Copy the returned `api_key` into secure backend configuration.
5. In **Authorize**, set **ConnectorApiKey** to the application key. Execute `GET /api/v1/connector/verify` and check its `application_id`.
6. Rotate the key using its returned key `id`. Verify that the old key now returns HTTP 401, then authorize with the replacement key and verify again.
7. Revoke the replacement using its new key ID. Verify that it returns HTTP 401 and that the key list contains revocation timestamps.

### Credential storage and scope

Administrator passwords use Argon2id. Administrator tokens use HS256 with a fixed issuer and audience, an expiry, and an active-account check on every protected request. For use beyond local development, use HTTPS and throttle login attempts at the deployment boundary.

Application keys use the format `snt_live_<32 hex characters>.<43 base64url characters>`. The prefix identifies the key record. The suffix provides 256 bits of cryptographic randomness. SQLite stores a SHA-256 digest, and verification compares digests in constant time after locating the prefix. Plaintext keys are returned only at issuance and rotation, with `Cache-Control: no-store`. Key lists and revocation responses contain metadata only.

The connector identity comes from the stored key-to-application foreign key. The application must be active and the credential unexpired and unrevoked. Successful verification updates the key’s last-used timestamp and the application’s last-connected timestamp in one transaction.

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Tests use temporary SQLite files to exercise connectivity, migrations, authentication, application isolation, and the key lifecycle.
