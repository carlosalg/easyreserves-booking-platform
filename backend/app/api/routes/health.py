import asyncio

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.logging import get_logger
from app.repositories import repositories

router = APIRouter(tags=["health"])
logger = get_logger("health")


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "environment": settings.environment}


@router.get("/health/live")
def live() -> dict:
    if not settings.health_check_enabled:
        return JSONResponse(status_code=404, content={"detail": "No disponible"})
    return {"status": "ok"}


@router.get("/health/ready")
async def ready():
    if not settings.health_check_enabled:
        return JSONResponse(status_code=404, content={"detail": "No disponible"})
    try:
        await asyncio.wait_for(
            asyncio.to_thread(repositories.health),
            timeout=settings.health_check_timeout_seconds,
        )
    except asyncio.TimeoutError:
        logger.warning(
            "health_ready_timeout",
            extra={"operation": "health.ready", "error_type": "TimeoutError"},
        )
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "checks": {"persistence": "unavailable"}},
        )
    except Exception as exc:
        logger.error(
            "health_ready_failed",
            extra={
                "operation": "health.ready",
                "error_type": type(exc).__name__,
            },
        )
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "checks": {"persistence": "unavailable"}},
        )
    return {"status": "ready", "checks": {"persistence": "ok"}}
