"""PRAGYA — FastAPI Main Entrypoint"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import make_asgi_app

from .core.config import settings
from .core.database import init_db
from .api import predictions, copilot, telemetry, topology

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Starting PRAGYA Backend API...")
    init_db()
    log.info("Database schema initialised.")
    yield
    log.info("Shutting down PRAGYA Backend API...")


app = FastAPI(
    title="PRAGYA NOC Copilot API",
    description=(
        "Predictive Risk Assessment & Guidance — air-gapped NOC Copilot backend. "
        "Provides predictions, SHAP explanations, RAG-augmented LLM copilot, "
        "and real-time telemetry snapshots."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ─────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Prometheus /metrics endpoint ──────────────────────────────────────────────
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)

# ── API routers ───────────────────────────────────────────────────────────────
app.include_router(
    predictions.router,
    prefix="/api/v1/predictions",
    tags=["Predictions"],
)
app.include_router(
    copilot.router,
    prefix="/api/v1/copilot",
    tags=["Copilot"],
)
app.include_router(
    telemetry.router,
    prefix="/api/v1/telemetry",
    tags=["Telemetry"],
)
app.include_router(
    topology.router,
    prefix="/api/v1/topology",
    tags=["Topology"],
)


# ── Health endpoints ──────────────────────────────────────────────────────────
@app.get("/health", tags=["System"])
def health_check():
    """Liveness probe — returns 200 when the server is accepting requests."""
    return {"status": "healthy", "version": "1.0.0"}


@app.get("/health/ready", tags=["System"])
async def readiness_check():
    """
    Readiness probe — checks that backing services are reachable.
    Returns 200 only when PostgreSQL is contactable.
    """
    import httpx
    from .core.database import SessionLocal

    checks: dict[str, str] = {}

    # PostgreSQL
    try:
        db = SessionLocal()
        db.execute(__import__("sqlalchemy").text("SELECT 1"))
        db.close()
        checks["postgres"] = "ok"
    except Exception as exc:
        checks["postgres"] = f"error: {exc}"

    # Prometheus
    try:
        async with httpx.AsyncClient() as client:
            r = await client.get(f"{settings.prometheus_url}/-/healthy", timeout=3.0)
            checks["prometheus"] = "ok" if r.status_code == 200 else f"http_{r.status_code}"
    except Exception as exc:
        checks["prometheus"] = f"error: {exc}"

    all_ok = all(v == "ok" for v in checks.values())
    return {"status": "ready" if all_ok else "degraded", "checks": checks}
