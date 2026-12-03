from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select

from ..models.registration import Application
from ..schemas.registration import ApplicationCreate, ApplicationDetails, ApplicationUpdate
from .dependencies import DatabaseSession, require_administrator

router = APIRouter(
    prefix="/api/v1/applications", tags=["applications"], dependencies=[Depends(require_administrator)],
)


def find_application(application_id: UUID, session: DatabaseSession) -> Application:
    application = session.get(Application, application_id)
    if application is None:
        raise HTTPException(404, "Application not found")
    return application


ManagedApplication = Annotated[Application, Depends(find_application)]


@router.post("", status_code=201, response_model=ApplicationDetails)
def register(data: ApplicationCreate, session: DatabaseSession) -> Application:
    application = Application(name=data.name, url=str(data.url), description=data.description)
    session.add(application)
    session.commit()
    return application


@router.get("", response_model=list[ApplicationDetails])
def list_applications(
    session: DatabaseSession,
    offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[Application]:
    statement = select(Application).order_by(Application.created_at, Application.id)
    return list(session.scalars(statement.offset(offset).limit(limit)))


@router.get("/{application_id}", response_model=ApplicationDetails)
def get_application(application: ManagedApplication) -> Application:
    return application


@router.patch("/{application_id}", response_model=ApplicationDetails)
def update_application(
    application: ManagedApplication, data: ApplicationUpdate, session: DatabaseSession,
) -> Application:
    for field, value in data.model_dump(mode="json", exclude_unset=True).items():
        setattr(application, field, value)
    session.commit()
    return application


@router.post("/{application_id}/activate", response_model=ApplicationDetails)
def activate(application: ManagedApplication, session: DatabaseSession) -> Application:
    application.active = True
    session.commit()
    return application


@router.post("/{application_id}/deactivate", response_model=ApplicationDetails)
def deactivate(application: ManagedApplication, session: DatabaseSession) -> Application:
    application.active = False
    session.commit()
    return application
