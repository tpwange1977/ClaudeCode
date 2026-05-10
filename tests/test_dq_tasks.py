"""Unit tests for DQ task computation logic (no DB needed — uses mocks)."""
import sys
import os
import uuid
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src", "worker"))

import pytest


# ── Completeness ──────────────────────────────────────────────────────────────

def test_completeness_full_coverage():
    from tasks.completeness import compute_completeness
    from worker_models import Device, Metric, DQResult

    device = Device()
    device.id = uuid.uuid4()
    device.status = "active"
    device.expected_interval_seconds = 60

    session = MagicMock()
    # Active devices
    session.scalars.return_value.all.return_value = [device]
    # distinct metrics — returns 2 metric names
    session.execute.return_value.scalars.return_value.all.return_value = ["cpu_pct", "memory_pct"]
    # actual count = 120 (matches expected for 1h window with 2 streams at 60s interval)
    session.scalar.return_value = 120

    results = compute_completeness(session, window_hours=1)
    assert len(results) == 1
    assert results[0].kpi_type == "completeness"
    assert results[0].score == 1.0


def test_completeness_partial_coverage():
    from tasks.completeness import compute_completeness
    from worker_models import Device

    device = Device()
    device.id = uuid.uuid4()
    device.status = "active"
    device.expected_interval_seconds = 60

    session = MagicMock()
    session.scalars.return_value.all.return_value = [device]
    session.execute.return_value.scalars.return_value.all.return_value = ["cpu_pct"]
    session.scalar.return_value = 30  # only half received

    results = compute_completeness(session, window_hours=1)
    assert results[0].score == pytest.approx(0.5, abs=0.01)


# ── Freshness ─────────────────────────────────────────────────────────────────

def test_freshness_current_device():
    from tasks.freshness import compute_freshness
    from worker_models import Device

    device = Device()
    device.id = uuid.uuid4()
    device.status = "active"
    device.expected_interval_seconds = 60

    session = MagicMock()
    session.scalars.return_value.all.return_value = [device]
    # last seen 10 seconds ago
    session.scalar.return_value = datetime.now(tz=timezone.utc) - timedelta(seconds=10)

    results = compute_freshness(session)
    assert results[0].kpi_type == "freshness"
    assert results[0].score > 0.9


def test_freshness_stale_device():
    from tasks.freshness import compute_freshness
    from worker_models import Device

    device = Device()
    device.id = uuid.uuid4()
    device.status = "active"
    device.expected_interval_seconds = 60

    session = MagicMock()
    session.scalars.return_value.all.return_value = [device]
    # last seen 600s ago (threshold = 60*3 = 180s → way over)
    session.scalar.return_value = datetime.now(tz=timezone.utc) - timedelta(seconds=600)

    results = compute_freshness(session)
    assert results[0].score == 0.0


def test_freshness_no_data():
    from tasks.freshness import compute_freshness
    from worker_models import Device

    device = Device()
    device.id = uuid.uuid4()
    device.status = "active"
    device.expected_interval_seconds = 60

    session = MagicMock()
    session.scalars.return_value.all.return_value = [device]
    session.scalar.return_value = None

    results = compute_freshness(session)
    assert results[0].score == 0.0


# ── Accuracy ──────────────────────────────────────────────────────────────────

def test_accuracy_all_valid():
    from tasks.accuracy import compute_accuracy
    from worker_models import Device

    device = Device()
    device.id = uuid.uuid4()
    device.status = "active"
    device.expected_interval_seconds = 60
    device.accuracy_rules = None

    session = MagicMock()
    session.scalars.return_value.all.return_value = [device]
    # All values valid
    session.execute.return_value.all.return_value = [
        ("cpu_pct", 55.0), ("cpu_pct", 30.0), ("memory_pct", 70.0)
    ]

    results = compute_accuracy(session)
    assert results[0].score == 1.0


def test_accuracy_with_violations():
    from tasks.accuracy import compute_accuracy
    from worker_models import Device

    device = Device()
    device.id = uuid.uuid4()
    device.status = "active"
    device.expected_interval_seconds = 60
    device.accuracy_rules = None

    session = MagicMock()
    session.scalars.return_value.all.return_value = [device]
    # One out-of-range value for cpu_pct
    session.execute.return_value.all.return_value = [
        ("cpu_pct", 50.0), ("cpu_pct", 110.0)  # 110 > 100 → invalid
    ]

    results = compute_accuracy(session)
    assert results[0].score == pytest.approx(0.5, abs=0.01)
