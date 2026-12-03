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

In future modules, administrators will register applications in the dashboard. Each protected backend will receive its application ID and API key through secure configuration. Its connector will authenticate to Sentinel AI, transmit security events scoped to that application, and retrieve the active application-specific blocklist. Sentinel AI will own detection, block decisions, and expiration. The connector will enforce those decisions at the protected backend. Future API authorization must derive application scope from the authenticated credential.

## Technology stack

Python 3.11 on Windows, FastAPI, Uvicorn, SQLite, SQLAlchemy 2.x, Pydantic v2, Pydantic Settings, Pytest, and HTTPX. Git tracks project source.

## Development roadmap

1. Backend foundation with configuration, database lifecycle, health checks, and documentation.
2. Application registration and credential lifecycle with a migration strategy and application-scoped authentication.
3. Connector middleware and authenticated event ingestion.
4. Rule-based detection, incident and audit history, severity classification, and application-specific blocklists.
5. Administrator workflows and real-time dashboard.
6. Network monitoring, ML evaluation and explainability, and supervised AI investigation and response.

## Current implementation status

Module 1 provides the FastAPI lifespan, SQLAlchemy engine and session factory, SQLite connectivity probes at startup and on health requests, structured application logging, sanitized request error handling, and Swagger documentation. The service can start when SQLite cannot connect so the health endpoint can report HTTP 503 and reflect later recovery. Tests use disposable SQLite files, including a filesystem failure and recovery case. Application registration, authentication, connectors, detection, response automation, dashboard, and AI remain roadmap items.

Validation on Windows with Python 3.11.8 passed all five tests and `pip check`. A live Uvicorn instance bound to `127.0.0.1` returned HTTP 200 for the root, health, Swagger, and OpenAPI routes. The health response confirmed a successful SQLite query. Starlette emitted a deprecation warning for its HTTPX-backed test client.
