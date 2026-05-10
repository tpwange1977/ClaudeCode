import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class DQResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_id: uuid.UUID
    kpi_type: str
    score: float
    details: dict[str, Any] | None
    computed_at: datetime


class KPIScorecard(BaseModel):
    completeness: float | None
    freshness: float | None
    accuracy: float | None
    consistency: float | None
    device_count: int
    window_hours: int
