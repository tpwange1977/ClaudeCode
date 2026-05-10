import uuid
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, model_validator


class MetricPoint(BaseModel):
    metric_name: str
    value: float
    unit: str
    collected_at: datetime | None = None

    @model_validator(mode="after")
    def default_collected_at(self) -> "MetricPoint":
        if self.collected_at is None:
            self.collected_at = datetime.now(tz=timezone.utc)
        return self


class MetricIngest(BaseModel):
    device_id: uuid.UUID
    metrics: list[MetricPoint]


class MetricRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_id: uuid.UUID
    metric_name: str
    value: float
    unit: str
    collected_at: datetime


class MetricQuery(BaseModel):
    device_id: uuid.UUID | None = None
    metric_name: str | None = None
    from_dt: datetime | None = None
    to_dt: datetime | None = None
    limit: int = 500
