"""Tests for /devices CRUD endpoints."""
import pytest


DEVICE_PAYLOAD = {
    "name": "test-router-01",
    "device_type": "network",
    "ip_address": "10.99.0.1",
    "status": "active",
    "expected_interval_seconds": 30,
}


def test_create_device(client):
    resp = client.post("/devices", json=DEVICE_PAYLOAD)
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "test-router-01"
    assert data["device_type"] == "network"
    assert "id" in data


def test_create_device_duplicate_name(client):
    client.post("/devices", json=DEVICE_PAYLOAD)
    resp = client.post("/devices", json=DEVICE_PAYLOAD)
    assert resp.status_code == 409


def test_list_devices(client):
    resp = client.get("/devices")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_get_device(client):
    create_resp = client.post("/devices", json={**DEVICE_PAYLOAD, "name": "test-get-device"})
    device_id = create_resp.json()["id"]
    resp = client.get(f"/devices/{device_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == device_id


def test_get_device_not_found(client):
    resp = client.get("/devices/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404


def test_update_device(client):
    create_resp = client.post("/devices", json={**DEVICE_PAYLOAD, "name": "test-update-device"})
    device_id = create_resp.json()["id"]
    resp = client.put(f"/devices/{device_id}", json={"status": "inactive"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "inactive"


def test_delete_device_soft(client):
    create_resp = client.post("/devices", json={**DEVICE_PAYLOAD, "name": "test-delete-device"})
    device_id = create_resp.json()["id"]
    resp = client.delete(f"/devices/{device_id}")
    assert resp.status_code == 204
    # Should still exist but as inactive
    get_resp = client.get(f"/devices/{device_id}")
    assert get_resp.json()["status"] == "inactive"


def test_filter_by_device_type(client):
    client.post("/devices", json={**DEVICE_PAYLOAD, "name": "filter-network-device"})
    resp = client.get("/devices?device_type=network")
    assert resp.status_code == 200
    for d in resp.json():
        assert d["device_type"] == "network"


def test_invalid_device_type(client):
    resp = client.post("/devices", json={**DEVICE_PAYLOAD, "name": "bad-type", "device_type": "printer"})
    assert resp.status_code == 422
