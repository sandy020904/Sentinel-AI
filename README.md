# Sentinel AI

Sentinel AI is a centralized security monitoring platform for multiple protected web applications. Module 1 provides the FastAPI and SQLite backend foundation.

## Windows PowerShell setup

Run the commands from the repository root. The virtual environment uses Python 3.11.

```powershell
Set-Location 'C:\Users\kotha\OneDrive\Desktop\Sentinel'
if (-not (Test-Path '.\.venv\Scripts\python.exe')) { py -3.11 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r .\sentinel_backend\requirements.txt
```

Configuration defaults work locally. Copy `.env.example` to `.env` to customize settings. Environment variables take precedence over values in `.env`. By default, SQLite stores its database in `sentinel.db` at the repository root. Relative paths in a custom database URL resolve from the process working directory.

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

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The tests use temporary SQLite files to exercise connectivity, failure, and recovery.
