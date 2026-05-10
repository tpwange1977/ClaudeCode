"""Device simulator — registers fake network & server devices and streams metrics."""
import asyncio
import os
import random
import time
import uuid
from datetime import datetime, timezone

import httpx

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")

DEVICE_PROFILES = [
    {
        "name": "core-router-01",
        "device_type": "network",
        "ip_address": "10.0.0.1",
        "expected_interval_seconds": 30,
        "accuracy_rules": {"rx_mbps": {"min": 0, "max": 10000}, "tx_mbps": {"min": 0, "max": 10000}},
        "metrics": [
            ("cpu_pct", 5, 40, "percent"),
            ("memory_pct", 20, 60, "percent"),
            ("rx_mbps", 100, 2000, "mbps"),
            ("tx_mbps", 50, 1500, "mbps"),
            ("latency_ms", 1, 10, "ms"),
            ("packet_loss_pct", 0, 0.5, "percent"),
        ],
    },
    {
        "name": "core-switch-01",
        "device_type": "network",
        "ip_address": "10.0.0.2",
        "expected_interval_seconds": 30,
        "accuracy_rules": {},
        "metrics": [
            ("cpu_pct", 2, 20, "percent"),
            ("memory_pct", 15, 50, "percent"),
            ("rx_mbps", 200, 3000, "mbps"),
            ("tx_mbps", 180, 2800, "mbps"),
            ("packet_loss_pct", 0, 0.2, "percent"),
        ],
    },
    {
        "name": "firewall-01",
        "device_type": "network",
        "ip_address": "10.0.0.3",
        "expected_interval_seconds": 30,
        "accuracy_rules": {},
        "metrics": [
            ("cpu_pct", 10, 70, "percent"),
            ("memory_pct", 30, 80, "percent"),
            ("rx_mbps", 50, 500, "mbps"),
            ("tx_mbps", 40, 450, "mbps"),
            ("latency_ms", 2, 15, "ms"),
        ],
    },
    {
        "name": "web-server-01",
        "device_type": "server",
        "ip_address": "192.168.1.10",
        "expected_interval_seconds": 60,
        "accuracy_rules": {"temperature_c": {"min": 20, "max": 90}},
        "metrics": [
            ("cpu_pct", 10, 80, "percent"),
            ("memory_pct", 40, 85, "percent"),
            ("disk_pct", 30, 70, "percent"),
            ("temperature_c", 35, 65, "celsius"),
            ("rx_mbps", 10, 200, "mbps"),
            ("tx_mbps", 20, 300, "mbps"),
        ],
    },
    {
        "name": "db-server-01",
        "device_type": "server",
        "ip_address": "192.168.1.20",
        "expected_interval_seconds": 60,
        "accuracy_rules": {},
        "metrics": [
            ("cpu_pct", 5, 60, "percent"),
            ("memory_pct", 60, 90, "percent"),
            ("disk_pct", 50, 80, "percent"),
            ("temperature_c", 40, 70, "celsius"),
            ("latency_ms", 0.5, 5, "ms"),
        ],
    },
    {
        "name": "app-server-01",
        "device_type": "server",
        "ip_address": "192.168.1.30",
        "expected_interval_seconds": 60,
        "accuracy_rules": {},
        "metrics": [
            ("cpu_pct", 20, 90, "percent"),
            ("memory_pct", 50, 88, "percent"),
            ("disk_pct", 25, 60, "percent"),
            ("temperature_c", 38, 72, "celsius"),
        ],
    },
]


def sample_metric(min_val: float, max_val: float, name: str, introduce_anomaly: bool) -> float:
    value = random.uniform(min_val, max_val)
    # Occasionally introduce anomalies for consistency KPI testing
    if introduce_anomaly and random.random() < 0.05:
        value = max_val * random.uniform(1.5, 2.5)
    # Occasionally introduce accuracy violations
    if name.endswith("_pct") and random.random() < 0.02:
        value = random.uniform(101, 120)
    return round(value, 3)


async def register_devices(client: httpx.AsyncClient) -> dict[str, str]:
    """Register all devices; return name→id mapping."""
    device_ids: dict[str, str] = {}
    for profile in DEVICE_PROFILES:
        payload = {
            "name": profile["name"],
            "device_type": profile["device_type"],
            "ip_address": profile["ip_address"],
            "expected_interval_seconds": profile["expected_interval_seconds"],
            "accuracy_rules": profile["accuracy_rules"],
        }
        resp = await client.post("/devices", json=payload)
        if resp.status_code in (200, 201):
            device_ids[profile["name"]] = resp.json()["id"]
            print(f"Registered {profile['name']} → {device_ids[profile['name']]}")
        elif resp.status_code == 409:
            # Already exists — fetch it
            list_resp = await client.get("/devices")
            for d in list_resp.json():
                if d["name"] == profile["name"]:
                    device_ids[profile["name"]] = d["id"]
                    print(f"Found existing {profile['name']} → {device_ids[profile['name']]}")
                    break
    return device_ids


async def send_metrics(client: httpx.AsyncClient, device_ids: dict[str, str]):
    """One round of metric sending for all devices."""
    now = datetime.now(tz=timezone.utc).isoformat()
    introduce_anomaly = random.random() < 0.1  # 10% chance of anomaly batch

    for profile in DEVICE_PROFILES:
        device_id = device_ids.get(profile["name"])
        if not device_id:
            continue

        # 5% chance to skip sending (simulates completeness failures)
        if random.random() < 0.05:
            continue

        metrics = [
            {
                "metric_name": name,
                "value": sample_metric(min_val, max_val, name, introduce_anomaly),
                "unit": unit,
                "collected_at": now,
            }
            for name, min_val, max_val, unit in profile["metrics"]
        ]

        resp = await client.post("/metrics/ingest", json={"device_id": device_id, "metrics": metrics})
        if resp.status_code != 202:
            print(f"Ingest error for {profile['name']}: {resp.status_code} {resp.text}")


async def wait_for_api(client: httpx.AsyncClient, retries: int = 30, delay: float = 2.0):
    for attempt in range(retries):
        try:
            resp = await client.get("/health")
            if resp.status_code == 200:
                print("API is ready.")
                return
        except Exception:
            pass
        print(f"Waiting for API... attempt {attempt + 1}/{retries}")
        await asyncio.sleep(delay)
    raise RuntimeError("API did not become ready in time")


async def main():
    async with httpx.AsyncClient(base_url=API_BASE_URL, timeout=10.0) as client:
        await wait_for_api(client)
        device_ids = await register_devices(client)

        interval = int(os.getenv("SIMULATOR_INTERVAL", "30"))
        print(f"Starting metric simulation every {interval}s for {len(device_ids)} devices...")
        while True:
            await send_metrics(client, device_ids)
            await asyncio.sleep(interval)


if __name__ == "__main__":
    asyncio.run(main())
