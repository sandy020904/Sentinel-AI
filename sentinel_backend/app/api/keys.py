from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select

from ..database.base import utc_now
from ..models.registration import ApplicationKey
from ..schemas.registration import IssuedKey, KeyCreate, KeyDetails
from ..services.application_keys import add_key, revoke_key, rotate_key
from .applications import ManagedApplication
from .dependencies import DatabaseSession, require_administrator

router = APIRouter(
    prefix="/api/v1/applications/{application_id}/keys",
    tags=["application API keys"],
    dependencies=[Depends(require_administrator)],
)


def find_key(key_id: UUID, application: ManagedApplication, session: DatabaseSession) -> ApplicationKey:
    key = session.scalar(
        select(ApplicationKey).where(ApplicationKey.id == key_id, ApplicationKey.application_id == application.id)
    )
    if key is None:
        raise HTTPException(404, "Application key not found")
    return key


ManagedKey = Annotated[ApplicationKey, Depends(find_key)]


def disclose_key(response: Response, key: ApplicationKey, plaintext: str) -> IssuedKey:
    response.headers["Cache-Control"] = "no-store"
    return IssuedKey(**KeyDetails.model_validate(key).model_dump(), api_key=plaintext)


@router.post("", status_code=201, response_model=IssuedKey)
def create_key(
    application: ManagedApplication, response: Response, session: DatabaseSession,
    data: KeyCreate = KeyCreate(),
) -> IssuedKey:
    if data.expires_at is not None and data.expires_at <= utc_now():
        raise HTTPException(422, "Expiration must be in the future")
    key, plaintext = add_key(session, application.id, data.description, data.expires_at)
    session.commit()
    return disclose_key(response, key, plaintext)


@router.get("", response_model=list[KeyDetails])
def list_keys(application: ManagedApplication, session: DatabaseSession) -> list[ApplicationKey]:
    statement = select(ApplicationKey).where(ApplicationKey.application_id == application.id)
    return list(session.scalars(statement.order_by(ApplicationKey.created_at, ApplicationKey.id)))


@router.post("/{key_id}/rotate", status_code=201, response_model=IssuedKey)
def rotate(key: ManagedKey, response: Response, session: DatabaseSession) -> IssuedKey:
    replacement = rotate_key(session, key)
    if replacement is None:
        raise HTTPException(409, "Expired or revoked keys cannot be rotated")
    new_key, plaintext = replacement
    return disclose_key(response, new_key, plaintext)


@router.post("/{key_id}/revoke", response_model=KeyDetails)
def revoke(key: ManagedKey, session: DatabaseSession) -> ApplicationKey:
    revoke_key(session, key)
    session.commit()
    return key
