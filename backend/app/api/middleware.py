from __future__ import annotations

import time

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.correlation import (
    CORRELATION_HEADER,
    reset_correlation_id,
    resolve_correlation_id,
    set_correlation_id,
)
from app.core.logging import get_logger
from app.core.metrics import metrics

logger = get_logger("http")


def _route_template(request: Request) -> str:
    route = request.scope.get("route")
    path = getattr(route, "path", None)
    return str(path) if path else "<unmatched>"


class ObservabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        correlation_id = resolve_correlation_id(
            request.headers.get(CORRELATION_HEADER)
        )
        token = set_correlation_id(correlation_id)
        method = request.method
        started = time.perf_counter()
        route = "<unmatched>"
        status_code = 500
        error_type: str | None = None
        failed = False
        try:
            response = await call_next(request)
            status_code = response.status_code
            route = _route_template(request)
            error_type = getattr(request.state, "error_type", None)
            response.headers[CORRELATION_HEADER] = correlation_id
            return response
        except Exception as exc:
            failed = True
            status_code = 500
            route = _route_template(request)
            error_type = type(exc).__name__
            logger.exception(
                "http_request_unhandled",
                extra={
                    "operation": f"{method} {route}",
                    "error_type": error_type,
                    "method": method,
                    "route": route,
                    "status_code": status_code,
                },
            )
            response = JSONResponse(
                status_code=500,
                content={
                    "detail": (
                        "El servidor no pudo completar la operación. "
                        "Inténtalo de nuevo."
                    )
                },
            )
            response.headers[CORRELATION_HEADER] = correlation_id
            return response
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            status_class = f"{status_code // 100}xx"
            labels = {
                "method": method,
                "route": route,
                "status_class": status_class,
            }
            metrics.increment("api.requests", labels=labels)
            metrics.observe(
                "api.duration_ms",
                duration_ms,
                labels={"method": method, "route": route},
            )
            if status_code >= 500:
                metrics.increment("api.errors", labels=labels)
            if not failed:
                level = (
                    "info"
                    if status_code < 400
                    else "warning"
                    if status_code < 500
                    else "error"
                )
                getattr(logger, level)(
                    "http_request",
                    extra={
                        "operation": f"{method} {route}",
                        "duration_ms": duration_ms,
                        "method": method,
                        "route": route,
                        "status_code": status_code,
                        "error_type": error_type,
                    },
                )
            reset_correlation_id(token)
