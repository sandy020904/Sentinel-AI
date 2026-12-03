from fastapi import APIRouter, Response

from ..schemas.registration import ConnectorVerification
from .dependencies import CurrentApplication

router = APIRouter(prefix="/api/v1/connector", tags=["connector authentication"])


@router.get("/verify", response_model=ConnectorVerification)
def verify(application: CurrentApplication, response: Response) -> ConnectorVerification:
    response.headers["Cache-Control"] = "no-store"
    return ConnectorVerification(application_id=application.id, application_name=application.name)
