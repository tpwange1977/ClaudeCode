import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator


class DeviceCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str
    device_type: str  # "network" | "server"
    ip_address: str
    status: str = "active"
    expected_interval_seconds: int = 60
    accuracy_rules: dict[str, Any] | None = None

    @field_validator("device_type")
    @classmethod
    def validate_device_type(cls, v: str) -> str:
        allowed = {"network", "server"}
        if v not in allowed:
            raise ValueError(f"device_type must be one of {allowed}")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        allowed = {"active", "inactive", "unknown"}
        if v not in allowed:
            raise ValueError(f"status must be one of {allowed}")
        return v


class DeviceUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = None
    device_type: str | None = None
    ip_address: str | None = None
    status: str | None = None
    expected_interval_seconds: int | None = None
    accuracy_rules: dict[str, Any] | None = None


class DeviceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    device_type: str
    ip_address: str
    status: str
    expected_interval_seconds: int
    accuracy_rules: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime | None
