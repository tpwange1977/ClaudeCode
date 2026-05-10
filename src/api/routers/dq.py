import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from database import get_db
from models.device import Device
from models.dq_result import DQResult
from schemas.dq_result import DQResultRead, KPIScorecard

router = APIRouter()

KPI_TYPES = ["completeness", "freshness", "accuracy", "consistency"]


@router.get("/kpis", response_model=KPIScorecard)
def get_aggregate_kpis(
    window_hours: int = Query(24, ge=1, le=168),
    db: Session = Depends(get_db),
):
    since = datetime.now(tz=timezone.utc) - timedelta(hours=window_hours)
    device_count = db.scalar(select(func.count(Device.id)).where(Device.status == "active")) or 0

    scores: dict[str, float | None] = {k: None for k in KPI_TYPES}
    for kpi in KPI_TYPES:
        avg = db.scalar(
            select(func.avg(DQResult.score)).where(
                DQResult.kpi_type == kpi,
                DQResult.computed_at >= since,
            )
        )
        scores[kpi] = round(float(avg), 4) if avg is not None else None

    return KPIScorecard(
        completeness=scores["completeness"],
        freshness=scores["freshness"],
        accuracy=scores["accuracy"],
        consistency=scores["consistency"],
        device_count=device_count,
        window_hours=window_hours,
    )


@router.get("/kpis/{device_id}", response_model=list[DQResultRead])
def get_device_kpis(
    device_id: uuid.UUID,
    window_hours: int = Query(24, ge=1, le=168),
    db: Session = Depends(get_db),
):
    since = datetime.now(tz=timezone.utc) - timedelta(hours=window_hours)
    rows = db.scalars(
        select(DQResult)
        .where(DQResult.device_id == device_id, DQResult.computed_at >= since)
        .order_by(DQResult.computed_at.desc())
        .limit(200)
    ).all()
    return rows


@router.get("/history", response_model=list[DQResultRead])
def get_kpi_history(
    device_id: Optional[uuid.UUID] = Query(None),
    kpi_type: Optional[str] = Query(None),
    from_dt: Optional[datetime] = Query(None),
    to_dt: Optional[datetime] = Query(None),
    limit: int = Query(500, le=2000),
    db: Session = Depends(get_db),
):
    q = select(DQResult)
    if device_id:
        q = q.where(DQResult.device_id == device_id)
    if kpi_type:
        q = q.where(DQResult.kpi_type == kpi_type)
    if from_dt:
        q = q.where(DQResult.computed_at >= from_dt)
    if to_dt:
        q = q.where(DQResult.computed_at <= to_dt)
    q = q.order_by(DQResult.computed_at.desc()).limit(limit)
    return db.scalars(q).all()


@router.post("/trigger", status_code=202)
def trigger_dq():
    from celery import Celery
    from config import settings
    celery_app = Celery(broker=settings.redis_url)
    celery_app.send_task("worker.tasks.pipeline.run_dq_pipeline")
    return {"status": "triggered"}
