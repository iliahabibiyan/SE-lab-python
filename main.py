"""S1 - Customer & Account Management service."""

import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db, run_migrations
from app.errors import ApiError, register_error_handlers
from app.middleware import correlation_middleware
from app.routers import accounts, auth, transfer_check, users
from app.seed import seed_demo_data
from app.tokens import get_secret
from app.events import start_outbox_relay


async def lifespan(app: FastAPI):
    run_migrations()
    if os.getenv("SEED_DATA") == "1":  # demo data (docker-compose turns it on)
        seed_demo_data()
    relay = start_outbox_relay()  # None when RABBITMQ_URL is not set
    try:
        yield
    finally:
        if relay:
            relay.stop()


app = FastAPI(title="S1 - Customer & Account Management", version="0.9.0", redirect_slashes=False, lifespan=lifespan)
app.middleware("http")(correlation_middleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Correlation-ID"],
)
register_error_handlers(app)
app.include_router(users.router)
app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(transfer_check.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
def ready(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise ApiError(503, "SERVICE_UNAVAILABLE", "Database is not reachable") from None
    return {"status": "ready"}
