import uuid
from datetime import datetime

from sqlalchemy import String, Float, DateTime, func, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class DQResult(Base):
    __tablename__ = "dq_results"
    __table_args__ = (
        Index("ix_dq_results_device_computed", "device_id", "computed_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    device_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("devices.id"), nullable=False)
    kpi_type: Mapped[str] = mapped_column(String(32), nullable=False)  # completeness|freshness|accuracy|consistency
    score: Mapped[float] = mapped_column(Float, nullable=False)
    details: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
