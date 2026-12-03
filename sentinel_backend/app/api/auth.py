from fastapi import APIRouter, Request, Response

from ..core.security import issue_token
from ..schemas.registration import AdministratorDetails, LoginRequest, LoginResponse
from ..services.administrators import authenticate_administrator
from .dependencies import CurrentAdministrator, DatabaseSession, admin_unauthorized, jwt_secret

router = APIRouter(prefix="/api/v1/auth", tags=["administrator authentication"])


@router.post("/login", response_model=LoginResponse)
def login(data: LoginRequest, request: Request, response: Response, session: DatabaseSession) -> LoginResponse:
    secret = jwt_secret(request)
    administrator = authenticate_administrator(session, data.username, data.password.get_secret_value())
    if administrator is None:
        raise admin_unauthorized()
    lifetime = request.app.state.settings.access_token_minutes * 60
    response.headers["Cache-Control"] = "no-store"
    return LoginResponse(access_token=issue_token(administrator.id, secret, lifetime), expires_in=lifetime)


@router.get("/me", response_model=AdministratorDetails)
def me(administrator: CurrentAdministrator) -> AdministratorDetails:
    return AdministratorDetails.model_validate(administrator)
