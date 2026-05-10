from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import engine, Base
from routers import devices, metrics, dq

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Infra Device Management & Data Platform",
    description="Manage network equipment and servers, ingest metrics, and track Data Quality KPIs.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(devices.router, prefix="/devices", tags=["Devices"])
app.include_router(metrics.router, prefix="/metrics", tags=["Metrics"])
app.include_router(dq.router, prefix="/dq", tags=["Data Quality"])


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}
