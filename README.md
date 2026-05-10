# Infra Device Management & Data Platform

A Python platform for managing network equipment and server/VM assets, collecting metrics, and presenting **Data Quality KPIs** on a live Streamlit dashboard.

## Architecture

```
simulator ──▶ FastAPI (port 8000) ──▶ PostgreSQL 16
                    │
                  Redis ◀──── Celery Worker (DQ Engine, every 60s)
                                      │
                           Streamlit Dashboard (port 8501)
```

### Services

| Service | Port | Description |
|---|---|---|
| `api` | 8000 | FastAPI REST API — device CRUD, metric ingestion, DQ query |
| `dashboard` | 8501 | Streamlit dashboard — KPI scorecards, heatmap, time-series |
| `worker` | — | Celery worker + beat — computes DQ KPIs every 60s |
| `postgres` | 5432 | PostgreSQL 16 — devices, metrics, dq_results |
| `redis` | 6379 | Redis — Celery broker |
| `simulator` | — | Fake device agents (demo profile only) |

### Data Quality KPIs

| KPI | Formula |
|---|---|
| **Completeness** | `received / expected` data points in the last window |
| **Freshness** | Linear decay from last metric timestamp vs. expected interval |
| **Accuracy** | `valid / total` values passing per-metric range rules |
| **Consistency** | `1 - anomaly_rate` using Z-score across device fleet |

## Quick Start

### Prerequisites
- Docker >= 24 and Docker Compose >= 2.20

### 1. Configure environment
```bash
cp .env.example .env
# Edit .env if you need custom passwords
```

### 2. Start core services
```bash
docker compose up --build
```

### 3. Start with device simulator (demo mode)
```bash
docker compose --profile demo up --build
```

### 4. Access the platform

| Interface | URL |
|---|---|
| **Streamlit Dashboard** | http://localhost:8501 |
| **API Swagger UI** | http://localhost:8000/docs |
| **API ReDoc** | http://localhost:8000/redoc |

### 5. Manually trigger DQ computation
```bash
curl -X POST http://localhost:8000/dq/trigger
```

## API Reference

### Devices
```
GET  /devices                  # List devices (filter: ?device_type=network&status=active)
POST /devices                  # Register device
GET  /devices/{id}             # Get device
PUT  /devices/{id}             # Update device
DEL  /devices/{id}             # Soft-delete (set status=inactive)
```

### Metrics
```
POST /metrics/ingest           # Batch ingest metric data
GET  /metrics                  # Query metrics (filter: device_id, metric_name, from_dt, to_dt)
```

### Data Quality
```
GET  /dq/kpis                  # Fleet-wide KPI scores (?window_hours=24)
GET  /dq/kpis/{device_id}      # Per-device scores
GET  /dq/history               # Score history (?device_id=&kpi_type=&from_dt=&to_dt=)
POST /dq/trigger               # Manually trigger DQ pipeline
```

## Development

### Run tests locally
```bash
pip install fastapi sqlalchemy alembic pydantic pydantic-settings psycopg2-binary httpx pytest
cd tests
pytest .. -v
```

### Project Structure
```
src/
├── api/         FastAPI application
├── worker/      Celery DQ engine (4 KPI tasks)
├── dashboard/   Streamlit dashboard
└── simulator/   Fake device simulator
alembic/         Database migrations
tests/           Pytest test suite
docker-compose.yml
```

## DQ Accuracy Rules

Per-device rules are stored in the `accuracy_rules` JSON column of each device. Example:
```json
{
  "cpu_pct":    { "min": 0,  "max": 100 },
  "temperature_c": { "min": -20, "max": 95 }
}
```

Fleet-wide defaults are defined in `src/worker/tasks/accuracy.py -> DEFAULT_RULES`.
