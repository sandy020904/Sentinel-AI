import argparse
import warnings
from getpass import GetPassWarning, getpass

from pydantic import TypeAdapter, ValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from .core.config import Settings
from .database.session import build_engine
from .schemas.registration import Username
from .services.administrators import create_administrator


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a Sentinel administrator")
    parser.add_argument("username")
    args = parser.parse_args()
    try:
        username = TypeAdapter(Username).validate_python(args.username)
    except ValidationError:
        parser.exit(2, "Invalid username. Use 1–64 letters, digits, dots, underscores or hyphens.\n")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            password = getpass("Password: ")
            confirmation = getpass("Confirm password: ")
    except (GetPassWarning, EOFError):
        parser.exit(2, "Run this command in an interactive terminal with hidden input.\n")
    if password != confirmation:
        parser.exit(2, "Passwords do not match.\n")

    engine = build_engine(Settings().database_url)
    try:
        with Session(engine) as session:
            create_administrator(session, username, password)
    except ValueError as error:
        parser.exit(2, f"{error}\n")
    except IntegrityError:
        parser.exit(2, "Username already exists.\n")
    except SQLAlchemyError:
        parser.exit(1, "Administrator creation failed. Check the database and migration status.\n")
    finally:
        engine.dispose()
    print(f"Created administrator {username}.")
