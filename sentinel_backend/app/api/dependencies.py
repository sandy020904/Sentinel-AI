from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy.orm import Session

from ..core.security import read_token
from ..database.session import get_session
from ..models.registration import Administrator, Application
from ..services.application_keys import authenticate_connector

DatabaseSession = Annotated[Session, Depends(get_session)]
admin_bearer = HTTPBearer(
    scheme_name="AdministratorBearer", bearerFormat="JWT", auto_error=False,
    description="Administrator access token from POST /api/v1/auth/login.",
)
connector_key = APIKeyHeader(
    name="X-API-Key", scheme_name="ConnectorApiKey", auto_error=False,
    description="Application API key issued by an administrator.",
)


def jwt_secret(request: Request) -> str:
    configured = request.app.state.settings.jwt_secret
    if configured is None or len(configured.get_secret_value().encode("utf-8")) < 32:
        raise HTTPException(503, "Administrator authentication is unavailable")
    return configured.get_secret_value()


def admin_unauthorized() -> HTTPException:
    return HTTPException(401, "Invalid administrator credentials", headers={"WWW-Authenticate": "Bearer"})


def require_administrator(
    request: Request,
    session: DatabaseSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(admin_bearer)],
) -> Administrator:
    if credentials is None:
        raise admin_unauthorized()
    try:
        administrator_id = read_token(credentials.credentials, jwt_secret(request))
    except (InvalidTokenError, TypeError, ValueError):
        raise admin_unauthorized() from None
    administrator = session.get(Administrator, administrator_id)
    if administrator is None or not administrator.active:
        raise admin_unauthorized()
    return administrator


def require_connector(
    session: DatabaseSession,
    api_key: Annotated[str | None, Depends(connector_key)],
) -> Application:
    application = authenticate_connector(session, api_key) if api_key else None
    if application is None:
        raise HTTPException(401, "Invalid application credentials", headers={"WWW-Authenticate": "APIKey"})
    return application


CurrentAdministrator = Annotated[Administrator, Depends(require_administrator)]
CurrentApplication = Annotated[Application, Depends(require_connector)]
