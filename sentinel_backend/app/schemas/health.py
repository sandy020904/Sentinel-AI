from typing import Literal

from pydantic import BaseModel


class ServiceStatus(BaseModel):
    application: str
    version: str
    status: Literal["running", "degraded"]


class HealthStatus(ServiceStatus):
    database: Literal["connected", "unavailable"]
