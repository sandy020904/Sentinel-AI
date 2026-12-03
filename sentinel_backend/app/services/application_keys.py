from datetime import datetime
from secrets import compare_digest
from uuid import UUID

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from ..core.security import KEY_PATTERN, generate_key, key_digest
from ..database.base import utc_now
from ..models.registration import Application, ApplicationKey


def add_key(
    session: Session, application_id: UUID, description: str | None, expires_at: datetime | None
) -> tuple[ApplicationKey, str]:
    prefix, plaintext, digest = generate_key()
    key = ApplicationKey(
        application_id=application_id, prefix=prefix, digest=digest,
        description=description, expires_at=expires_at,
    )
    session.add(key)
    return key, plaintext


def revoke_key(session: Session, key: ApplicationKey, *, require_unexpired: bool = False) -> bool:
    now = utc_now()
    statement = update(ApplicationKey).where(
        ApplicationKey.id == key.id,
        ApplicationKey.application_id == key.application_id,
        ApplicationKey.revoked_at.is_(None),
    )
    if require_unexpired:
        statement = statement.where(or_(ApplicationKey.expires_at.is_(None), ApplicationKey.expires_at > now))
    return session.scalar(statement.values(revoked_at=now).returning(ApplicationKey.id)) is not None


def rotate_key(session: Session, key: ApplicationKey) -> tuple[ApplicationKey, str] | None:
    if not revoke_key(session, key, require_unexpired=True):
        return None
    replacement = add_key(session, key.application_id, key.description, key.expires_at)
    session.commit()
    return replacement


def authenticate_connector(session: Session, plaintext: str) -> Application | None:
    match = KEY_PATTERN.fullmatch(plaintext)
    if match is None:
        return None
    key = session.scalar(select(ApplicationKey).where(ApplicationKey.prefix == match[1]))
    if key is None or not compare_digest(key.digest, key_digest(plaintext)):
        return None

    now = utc_now()
    # Recheck eligibility in the write so rotation, revocation and deactivation
    # cannot race with successful authentication and timestamp updates.
    application_id = session.scalar(
        update(ApplicationKey)
        .where(
            ApplicationKey.id == key.id,
            ApplicationKey.revoked_at.is_(None),
            or_(ApplicationKey.expires_at.is_(None), ApplicationKey.expires_at > now),
            select(Application.id)
            .where(Application.id == ApplicationKey.application_id, Application.active.is_(True))
            .exists(),
        )
        .values(last_used_at=now)
        .returning(ApplicationKey.application_id)
    )
    if application_id is None:
        return None

    application = session.get(Application, application_id)
    if application is None:
        raise RuntimeError("Authenticated application is missing")
    application.last_connected_at = now
    session.commit()
    return application
