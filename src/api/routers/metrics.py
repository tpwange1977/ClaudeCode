import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, insert
from sqlalchemy.orm import Session

from database import get_db
from models.device import Device
from models.metric import Metric
from schemas.metric import MetricIngest, MetricRead

router = APIRouter()


@router.post("/ingest", status_code=202)
def ingest_metrics(payload: MetricIngest, db: Session = Depends(get_db)):
    device = db.get(Device, payload.device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")

    rows = [
        {
            "id": uuid.uuid4(),
            "device_id": payload.device_id,
            "metric_name": m.metric_name,
            "value": m.value,
            "unit": m.unit,
            "collected_at": m.collected_at or datetime.now(tz=timezone.utc),
        }
        for m in payload.metrics
    ]
    db.execute(insert(Metric), rows)
    db.commit()
    return {"inserted_count": len(rows)}


@router.get("", response_model=list[MetricRead])
def list_metrics(
    device_id: Optional[uuid.UUID] = Query(None),
    metric_name: Optional[str] = Query(None),
    from_dt: Optional[datetime] = Query(None),
    to_dt: Optional[datetime] = Query(None),
    limit: int = Query(500, le=5000),
    db: Session = Depends(get_db),
):
    q = select(Metric)
    if device_id:
        q = q.where(Metric.device_id == device_id)
    if metric_name:
        q = q.where(Metric.metric_name == metric_name)
    if from_dt:
        q = q.where(Metric.collected_at >= from_dt)
    if to_dt:
        q = q.where(Metric.collected_at <= to_dt)
    q = q.order_by(Metric.collected_at.desc()).limit(limit)
    return db.scalars(q).all()
