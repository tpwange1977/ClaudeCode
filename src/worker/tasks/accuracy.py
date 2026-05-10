"""Accuracy KPI: fraction of values passing range validation rules."""
import uuid
from datetime import datetime, timezone, timedelta

from sqlalchemy import select, func, case
from sqlalchemy.orm import Session

from worker_models import Device, Metric, DQResult

# Default fleet-wide rules; per-device rules in device.accuracy_rules override these
DEFAULT_RULES: dict[str, dict] = {
    "cpu_pct": {"min": 0.0, "max": 100.0},
    "memory_pct": {"min": 0.0, "max": 100.0},
    "disk_pct": {"min": 0.0, "max": 100.0},
    "temperature_c": {"min": -20.0, "max": 100.0},
    "rx_mbps": {"min": 0.0, "max": 100000.0},
    "tx_mbps": {"min": 0.0, "max": 100000.0},
    "latency_ms": {"min": 0.0, "max": 60000.0},
    "packet_loss_pct": {"min": 0.0, "max": 100.0},
}


def compute_accuracy(session: Session, window_hours: int = 1) -> list[DQResult]:
    since = datetime.now(tz=timezone.utc) - timedelta(hours=window_hours)
    devices = session.scalars(select(Device).where(Device.status == "active")).all()
    results = []

    for device in devices:
        rules = {**DEFAULT_RULES, **(device.accuracy_rules or {})}
        metric_names = list(rules.keys())

        metrics = session.execute(
            select(Metric.metric_name, Metric.value).where(
                Metric.device_id == device.id,
                Metric.collected_at >= since,
                Metric.metric_name.in_(metric_names),
            )
        ).all()

        if not metrics:
            results.append(
                DQResult(
                    id=uuid.uuid4(),
                    device_id=device.id,
                    kpi_type="accuracy",
                    score=1.0,
                    details={"by_metric": {}, "total_evaluated": 0},
                )
            )
            continue

        by_metric: dict[str, dict] = {}
        total_valid = 0
        total_evaluated = 0

        for metric_name, value in metrics:
            rule = rules.get(metric_name)
            if rule is None:
                continue
            is_valid = True
            if rule.get("min") is not None and value < rule["min"]:
                is_valid = False
            if rule.get("max") is not None and value > rule["max"]:
                is_valid = False

            entry = by_metric.setdefault(metric_name, {"valid": 0, "total": 0})
            entry["total"] += 1
            if is_valid:
                entry["valid"] += 1
                total_valid += 1
            total_evaluated += 1

        score = total_valid / total_evaluated if total_evaluated > 0 else 1.0
        results.append(
            DQResult(
                id=uuid.uuid4(),
                device_id=device.id,
                kpi_type="accuracy",
                score=round(score, 4),
                details={"by_metric": by_metric, "total_evaluated": total_evaluated},
            )
        )
    return results
