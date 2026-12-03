from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    AnyHttpUrl,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    model_validator,
)


def validate_url(url: AnyHttpUrl) -> AnyHttpUrl:
    if url.username is not None or url.password is not None or len(str(url)) > 2048:
        raise ValueError("Use an HTTP(S) URL without credentials and at most 2048 characters")
    return url


Username = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[a-zA-Z0-9_.-]{1,64}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
ApplicationURL = Annotated[AnyHttpUrl, AfterValidator(validate_url)]
Description = Annotated[str, StringConstraints(max_length=2000)]


class LoginRequest(BaseModel):
    username: Username
    password: SecretStr = Field(min_length=1, max_length=1024)


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class AdministratorDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    username: str
    active: bool
    created_at: datetime
    updated_at: datetime


class ApplicationCreate(BaseModel):
    name: Name
    url: ApplicationURL
    description: Description | None = None


class ApplicationUpdate(BaseModel):
    name: Name | None = None
    url: ApplicationURL | None = None
    description: Description | None = None

    @model_validator(mode="after")
    def validate_patch(self) -> Self:
        for field in ("name", "url"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ApplicationDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    url: str
    description: str | None
    active: bool
    created_at: datetime
    updated_at: datetime
    last_connected_at: datetime | None


class KeyCreate(BaseModel):
    description: Description | None = None
    expires_at: AwareDatetime | None = None


class KeyDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    application_id: UUID
    prefix: str
    description: str | None
    created_at: datetime
    expires_at: datetime | None
    revoked_at: datetime | None
    last_used_at: datetime | None


class IssuedKey(KeyDetails):
    api_key: str


class ConnectorVerification(BaseModel):
    application_id: UUID
    application_name: str
    status: Literal["verified"] = "verified"
