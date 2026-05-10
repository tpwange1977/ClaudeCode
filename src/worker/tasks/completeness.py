"""Completeness KPI: fraction of expected metric data points actually received."""
import uuid
import math
from datetime import datetime, timezone, timedelta

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from worker_models import Device, Metric, DQResult


def compute_completeness(session: Session, window_hours: int = 1) -> list[DQResult]:
    since = datetime.now(tz=timezone.utc) - timedelta(hours=window_hours)
    devices = session.scalars(select(Device).where(Device.status == "active")).all()
    results = []

    for device in devices:
        window_seconds = window_hours * 3600
        # count distinct metric names to know how many streams we expect
        distinct_metrics_row = session.execute(
            select(Metric.metric_name)
            .where(Metric.device_id == device.id)
            .distinct()
        ).scalars().all()

        n_streams = len(distinct_metrics_row) or 1
        expected = math.floor(window_seconds / device.expected_interval_seconds) * n_streams
        actual = session.scalar(
            select(func.count(Metric.id)).where(
                Metric.device_id == device.id,
                Metric.collected_at >= since,
            )
        ) or 0

        score = min(actual / expected, 1.0) if expected > 0 else 0.0
        results.append(
            DQResult(
                id=uuid.uuid4(),
                device_id=device.id,
                kpi_type="completeness",
                score=round(score, 4),
                details={
                    "expected": expected,
                    "received": actual,
                    "distinct_metric_streams": n_streams,
                    "window_hours": window_hours,
                },
            )
        )
    return results
