"""S1 - Customer & Account Management service."""

import os

from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.admission import AdmissionControlMiddleware, check_limit_fits_the_pool
from app.body_limit import BodyLimitMiddleware
from app.cleanup import start_cleaner
from app.database import MAX_OVERFLOW, POOL_SIZE, get_db, run_migrations
from app.errors import ApiError, register_error_handlers
from app.events import start_outbox_relay
from app.metrics import MetricsMiddleware, metrics_response
from app.middleware import correlation_middleware
from app.routers import accounts, audit_log, auth, transfer_check, users
from app.s2_sync import start_s2_relay
from app.seed import seed_demo_data


async def lifespan(app: FastAPI):
    run_migrations()
    s2_relay = start_s2_relay()  # tells S2 about changes, in the background; None when S2_BASE_URL is not set
    if os.getenv("SEED_DATA") == "1":  # demo data (docker-compose turns it on)
        seed_demo_data()
    relay = start_outbox_relay()  # None when RABBITMQ_URL is not set
    cleaner = start_cleaner()  # removes old Idempotency-Keys once an hour
    try:
        yield
    finally:
        if s2_relay:
            s2_relay.stop()
        cleaner.stop()
        if relay:
            relay.stop()


# Session 11: few requests inside the service at the same time, and always fewer than the pool of database connections
# can carry (app/admission.py).
MAX_IN_FLIGHT = int(os.getenv("MAX_IN_FLIGHT") or 4)  # measured: 4 is better than 6 and 12 (docs/performance.md)
MAX_QUEUE_WAIT_SECONDS = float(os.getenv("MAX_QUEUE_WAIT_SECONDS") or 0.5)
# login, registration and the like run bcrypt: their own places, so that they can not take those of the others
MAX_PASSWORD_IN_FLIGHT = int(os.getenv("MAX_PASSWORD_IN_FLIGHT") or 2)
MAX_PASSWORD_QUEUE_WAIT_SECONDS = float(os.getenv("MAX_PASSWORD_QUEUE_WAIT_SECONDS") or 10)
check_limit_fits_the_pool(MAX_IN_FLIGHT + MAX_PASSWORD_IN_FLIGHT, POOL_SIZE + MAX_OVERFLOW)

app = FastAPI(title="S1 - Customer & Account Management", version="0.12.1", redirect_slashes=False, lifespan=lifespan)
app.add_middleware(BodyLimitMiddleware)  # added first = innermost: its 413 has the correlation id and the CORS headers
app.add_middleware(
    AdmissionControlMiddleware,
    limit=MAX_IN_FLIGHT,
    max_wait=MAX_QUEUE_WAIT_SECONDS,
    password_limit=MAX_PASSWORD_IN_FLIGHT,
    password_max_wait=MAX_PASSWORD_QUEUE_WAIT_SECONDS,
)
app.middleware("http")(correlation_middleware)  # outside admission: its 503 has a correlation id and is logged
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Correlation-ID"],
)
app.add_middleware(MetricsMiddleware)  # added last = outermost: it measures the whole request, CORS included
register_error_handlers(app)
app.include_router(users.router)
app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(transfer_check.router)
app.include_router(audit_log.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/metrics", include_in_schema=False)
async def metrics() -> Response:
    """For Prometheus. Not part of the API contract, and nginx of the frontend does not forward it."""
    return metrics_response()


@app.get("/ready")
def ready(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise ApiError(503, "SERVICE_UNAVAILABLE", "Database is not reachable") from None
    return {"status": "ready"}
