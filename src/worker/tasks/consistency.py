"""Consistency KPI: Z-score fleet anomaly detection across devices of the same type."""
import uuid
from datetime import datetime, timezone, timedelta

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from worker_models import Device, Metric, DQResult

Z_THRESHOLD = 2.5


def compute_consistency(session: Session, window_hours: int = 1) -> list[DQResult]:
    since = datetime.now(tz=timezone.utc) - timedelta(hours=window_hours)
    devices = session.scalars(select(Device).where(Device.status == "active")).all()
    if not devices:
        return []

    # Build fleet matrix: {device_id -> {metric_name -> mean_value}}
    device_map: dict[str, Device] = {str(d.id): d for d in devices}
    device_type_groups: dict[str, list[str]] = {}
    for d in devices:
        device_type_groups.setdefault(d.device_type, []).append(str(d.id))

    # Fetch all metrics in window for all devices in one query
    rows = session.execute(
        select(Metric.device_id, Metric.metric_name, Metric.value).where(
            Metric.collected_at >= since,
            Metric.device_id.in_([d.id for d in devices]),
        )
    ).all()

    # Aggregate per device+metric_name
    device_metric_values: dict[str, dict[str, list[float]]] = {}
    for device_id, metric_name, value in rows:
        key = str(device_id)
        device_metric_values.setdefault(key, {}).setdefault(metric_name, []).append(value)

    device_metric_mean: dict[str, dict[str, float]] = {
        dev_id: {mn: float(np.mean(vals)) for mn, vals in metrics.items()}
        for dev_id, metrics in device_metric_values.items()
    }

    results = []
    for device in devices:
        dev_id = str(device.id)
        peer_ids = device_type_groups.get(device.device_type, [])

        if len(peer_ids) < 2:
            # Can't compute fleet stats with only one device
            results.append(
                DQResult(
                    id=uuid.uuid4(),
                    device_id=device.id,
                    kpi_type="consistency",
                    score=1.0,
                    details={"reason": "single device in type group"},
                )
            )
            continue

        this_metrics = device_metric_mean.get(dev_id, {})
        if not this_metrics:
            results.append(
                DQResult(
                    id=uuid.uuid4(),
                    device_id=device.id,
                    kpi_type="consistency",
                    score=0.0,
                    details={"reason": "no metrics in window"},
                )
            )
            continue

        anomaly_detail: dict[str, dict] = {}
        anomaly_count = 0
        evaluated_count = 0

        for metric_name, this_mean in this_metrics.items():
            peer_means = [
                device_metric_mean[pid][metric_name]
                for pid in peer_ids
                if pid in device_metric_mean and metric_name in device_metric_mean[pid]
            ]
            if len(peer_means) < 2:
                continue

            fleet_mean = float(np.mean(peer_means))
            fleet_std = float(np.std(peer_means, ddof=1))

            if fleet_std < 1e-9:
                z_score = 0.0
            else:
                z_score = abs(this_mean - fleet_mean) / fleet_std

            is_anomaly = z_score > Z_THRESHOLD
            anomaly_detail[metric_name] = {
                "this_mean": round(this_mean, 4),
                "fleet_mean": round(fleet_mean, 4),
                "fleet_std": round(fleet_std, 4),
                "z_score": round(z_score, 4),
                "is_anomaly": is_anomaly,
            }
            if is_anomaly:
                anomaly_count += 1
            evaluated_count += 1

        score = 1.0 - (anomaly_count / evaluated_count) if evaluated_count > 0 else 1.0
        results.append(
            DQResult(
                id=uuid.uuid4(),
                device_id=device.id,
                kpi_type="consistency",
                score=round(score, 4),
                details={
                    "by_metric": anomaly_detail,
                    "anomaly_count": anomaly_count,
                    "evaluated_count": evaluated_count,
                    "z_threshold": Z_THRESHOLD,
                },
            )
        )
    return results
