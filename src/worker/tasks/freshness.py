"""Freshness KPI: how recent the latest data point from each device is."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from worker_models import Device, Metric, DQResult

FRESHNESS_MULTIPLIER = 3  # stale if gap > multiplier * expected_interval


def compute_freshness(session: Session, window_hours: int = 1) -> list[DQResult]:
    devices = session.scalars(select(Device).where(Device.status == "active")).all()
    now = datetime.now(tz=timezone.utc)
    results = []

    for device in devices:
        last_seen_ts = session.scalar(
            select(func.max(Metric.collected_at)).where(Metric.device_id == device.id)
        )

        if last_seen_ts is None:
            results.append(
                DQResult(
                    id=uuid.uuid4(),
                    device_id=device.id,
                    kpi_type="freshness",
                    score=0.0,
                    details={"last_seen": None, "staleness_seconds": None, "threshold_seconds": None},
                )
            )
            continue

        if last_seen_ts.tzinfo is None:
            last_seen_ts = last_seen_ts.replace(tzinfo=timezone.utc)

        staleness = (now - last_seen_ts).total_seconds()
        threshold = device.expected_interval_seconds * FRESHNESS_MULTIPLIER
        score = max(0.0, 1.0 - staleness / threshold)

        results.append(
            DQResult(
                id=uuid.uuid4(),
                device_id=device.id,
                kpi_type="freshness",
                score=round(score, 4),
                details={
                    "last_seen": last_seen_ts.isoformat(),
                    "staleness_seconds": round(staleness, 1),
                    "threshold_seconds": threshold,
                },
            )
        )
    return results
