# Sentinel AI project context

## Objective

Provide centralized security monitoring, threat detection, and incident response for multiple web applications through authenticated backend connectors. Keep the platform independent of each protected application and its framework.

## Basic version

- Register multiple applications and issue unique application IDs and API keys.
- Authenticate security event ingestion and classify threats using rules and severity levels.
- Support automatic temporary IP blocks for high-confidence threats, administrator blocking and unblocking, and expiration of application-specific blocklist entries.
- Keep incident history and audit logs, expose real-time monitoring through a dashboard, and provide connector middleware for protected applications.

## Advanced version

- Monitor network traffic and classify traffic with Random Forest and XGBoost. Detect anomalies with Isolation Forest and explain predictions with SHAP.
- Use LangGraph agents for investigation, risk assessment, countermeasure recommendations, and report generation.
- Support human-supervised incident response and evaluate models against public cybersecurity datasets.

## System architecture

FastAPI exposes versioned API routes and manages database resources through its lifespan. Pydantic defines response contracts and environment-based settings. SQLAlchemy 2.x manages the SQLite engine and request-scoped sessions. Application workflows, persistence models, detection, and response policy have dedicated package boundaries.

Administrators currently register applications and issue credentials through the API. A future dashboard will use the same management API. Each protected backend will receive its API key through secure configuration. Its connector will authenticate to Sentinel AI, transmit security events scoped to that application, and retrieve the active application-specific blocklist. Sentinel AI will own detection, block decisions, and expiration. The connector will enforce those decisions at the protected backend. Future routes must derive application scope from the reusable connector authentication dependency.

## Technology stack

Python 3.11 on Windows, FastAPI, Uvicorn, SQLite, SQLAlchemy 2.x, Alembic, Pydantic v2, Pydantic Settings, Argon2id, PyJWT, Pytest, and HTTPX. Git tracks project source.

## Development roadmap

1. Backend foundation with configuration, database lifecycle, health checks, and documentation.
2. Application registration and credential lifecycle with a migration strategy and application-scoped authentication.
3. Connector middleware and authenticated event ingestion.
4. Rule-based detection, incident and audit history, severity classification, and application-specific blocklists.
5. Administrator workflows and real-time dashboard.
6. Network monitoring, ML evaluation and explainability, and supervised AI investigation and response.

## Current implementation status

Module 1 provides the FastAPI lifespan, SQLite connectivity probes, structured application logging, and Swagger documentation. The health endpoint reports HTTP 503 when SQLite is unavailable and reflects later recovery.

Module 2 adds an interactive administrator CLI, Argon2id password verification, expiring administrator JWTs, application registration and status management, and API key issuance, revocation, and rotation. Alembic revision `0001_registration` owns the schema. Applications and keys are linked by a foreign key. Connector verification authenticates through that relationship and records activity timestamps. Actual connector middleware, event ingestion, detection, response automation, dashboard, and AI remain roadmap items.

Validation on Windows with Python 3.11.8 passed 27 tests, including all five Module 1 tests. Alembic upgraded the local SQLite database to `0001_registration`, initialized fresh test databases, and reported no model drift. Tests preserved an existing SQLite table, exercised concurrent rotation, and confirmed that a failed replacement rolls back revocation. A loopback Uvicorn session verified administrator login, application registration, connector authentication and isolation, key rotation and revocation, and the Module 1 root, health, and documentation routes. `pip check` passed. Starlette still emits a deprecation warning for its HTTPX-backed test client.
