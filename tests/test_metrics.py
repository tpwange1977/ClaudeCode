"""Tests for /metrics endpoints."""
import pytest
from datetime import datetime, timezone


DEVICE_PAYLOAD = {
    "name": "metrics-test-device",
    "device_type": "server",
    "ip_address": "192.168.99.1",
    "status": "active",
    "expected_interval_seconds": 60,
}


@pytest.fixture
def device_id(client):
    resp = client.post("/devices", json=DEVICE_PAYLOAD)
    if resp.status_code == 409:
        # already exists
        resp = client.get("/devices")
        for d in resp.json():
            if d["name"] == DEVICE_PAYLOAD["name"]:
                return d["id"]
    return resp.json()["id"]


def test_ingest_metrics(client, device_id):
    payload = {
        "device_id": device_id,
        "metrics": [
            {"metric_name": "cpu_pct", "value": 45.2, "unit": "percent"},
            {"metric_name": "memory_pct", "value": 78.1, "unit": "percent"},
        ],
    }
    resp = client.post("/metrics/ingest", json=payload)
    assert resp.status_code == 202
    assert resp.json()["inserted_count"] == 2


def test_ingest_unknown_device(client):
    payload = {
        "device_id": "00000000-0000-0000-0000-000000000000",
        "metrics": [{"metric_name": "cpu_pct", "value": 10.0, "unit": "percent"}],
    }
    resp = client.post("/metrics/ingest", json=payload)
    assert resp.status_code == 404


def test_list_metrics(client, device_id):
    # Ingest some
    client.post("/metrics/ingest", json={
        "device_id": device_id,
        "metrics": [{"metric_name": "disk_pct", "value": 55.0, "unit": "percent"}],
    })
    resp = client.get(f"/metrics?device_id={device_id}")
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


def test_list_metrics_filter_name(client, device_id):
    resp = client.get(f"/metrics?device_id={device_id}&metric_name=cpu_pct")
    assert resp.status_code == 200
    for m in resp.json():
        assert m["metric_name"] == "cpu_pct"
