from typing import Literal

from alembic import context

from sentinel_backend.app.core.config import Settings
from sentinel_backend.app.database.base import Base, UTCDateTime
from sentinel_backend.app.database.session import build_engine
from sentinel_backend.app.models import registration  # Registers model metadata.

database_url = context.config.attributes.get("database_url") or Settings().database_url


def render_item(item_type: str, item: object, _autogen_context: object) -> str | Literal[False]:
    if item_type == "type" and isinstance(item, UTCDateTime):
        return "sa.DateTime()"
    return False


if context.is_offline_mode():
    context.configure(url=database_url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = build_engine(database_url)
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=Base.metadata, render_item=render_item)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
