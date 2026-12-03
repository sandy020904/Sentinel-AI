from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.security import DUMMY_PASSWORD_HASH, password_hasher, verify_password
from ..models.registration import Administrator


def create_administrator(session: Session, username: str, password: str) -> Administrator:
    if not 12 <= len(password) <= 1024:
        raise ValueError("Use a password between 12 and 1024 characters")
    administrator = Administrator(username=username, password_hash=password_hasher.hash(password))
    session.add(administrator)
    session.commit()
    return administrator


def authenticate_administrator(session: Session, username: str, password: str) -> Administrator | None:
    administrator = session.scalar(select(Administrator).where(Administrator.username == username))
    encoded = administrator.password_hash if administrator else DUMMY_PASSWORD_HASH
    if verify_password(encoded, password) and administrator and administrator.active:
        return administrator
    return None
