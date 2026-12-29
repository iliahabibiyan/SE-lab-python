import json
import logging
import os
import re
from datetime import datetime, timezone

from fastapi import Request

from app.utils import new_id

LOG_LEVEL = logging.getLevelNamesMapping().get(os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO)
logging.basicConfig(level=LOG_LEVEL, format="%(message)s")
logger = logging.getLogger("labbank")

# what is taken over from the caller: at most 64 harmless characters (S2 refuses a longer one)
CORRELATION_ID = re.compile(r"[A-Za-z0-9._:-]{1,64}")


async def correlation_middleware(request: Request, call_next):
    """GEN-08 / GEN-11: keep X-Correlation-ID and write one JSON log line per request."""
    correlation_id = request.headers.get("X-Correlation-ID") or ""
    if not CORRELATION_ID.fullmatch(correlation_id):
        correlation_id = new_id()
    request.state.correlation_id = correlation_id
    response = await call_next(request)
    response.headers["X-Correlation-ID"] = correlation_id
    logger.info(
        json.dumps(
            {
                "level": "INFO",
                "time": datetime.now(timezone.utc).isoformat(),
                "service": "S1-ACC",
                "correlation_id": correlation_id,
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
            }
        )
    )
    return response
