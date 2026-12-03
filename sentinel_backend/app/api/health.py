from fastapi import APIRouter, Request, Response, status

from ..database.session import check_database
from ..schemas.health import HealthStatus

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get(
    "/health",
    response_model=HealthStatus,
    responses={503: {"model": HealthStatus, "description": "Database unavailable"}},
)
def health(request: Request, response: Response) -> HealthStatus:
    settings = request.app.state.settings
    connected = check_database(request.app.state.engine)
    if not connected:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthStatus(
        application=settings.application_name,
        version=settings.version,
        status="running" if connected else "degraded",
        database="connected" if connected else "unavailable",
    )
