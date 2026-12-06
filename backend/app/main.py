from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.middleware import ObservabilityMiddleware
from app.api.routes import (
    auth,
    bookings,
    companies,
    events,
    favorites,
    health,
    profiles,
    recommendations,
    reviews,
    users,
)
from app.core.config import settings
from app.core.logging import configure_logging
from app.core.metrics import metrics
from app.repositories.base import (
    PersistenceBusyError,
    PersistenceConflictError,
    PersistenceError,
)
from app.services.local_seed import seed_local_data


def create_app() -> FastAPI:
    settings.validate()
    configure_logging(settings)
    application = FastAPI(title=settings.app_name, version=settings.app_version)

    @application.exception_handler(PersistenceConflictError)
    async def persistence_conflict(
        request: Request, exc: PersistenceConflictError
    ) -> JSONResponse:
        request.state.error_type = type(exc).__name__
        route = getattr(request.scope.get("route"), "path", "<unmatched>")
        metrics.increment(
            "persistence.conflicts", labels={"operation": route}
        )
        return JSONResponse(
            status_code=409,
            content={
                "detail": str(exc)
                or "La operación entró en conflicto con otra solicitud."
            },
        )

    @application.exception_handler(PersistenceBusyError)
    async def persistence_busy(
        request: Request, exc: PersistenceBusyError
    ) -> JSONResponse:
        request.state.error_type = type(exc).__name__
        route = getattr(request.scope.get("route"), "path", "<unmatched>")
        metrics.increment("persistence.busy", labels={"operation": route})
        return JSONResponse(
            status_code=503,
            content={
                "detail": str(exc)
                or "La persistencia está ocupada; reintenta la operación."
            },
        )

    @application.exception_handler(PersistenceError)
    async def persistence_error(
        request: Request, exc: PersistenceError
    ) -> JSONResponse:
        request.state.error_type = type(exc).__name__
        route = getattr(request.scope.get("route"), "path", "<unmatched>")
        metrics.increment(
            "persistence.errors", labels={"operation": route}
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "No se pudo completar la operación de persistencia."},
        )

    application.add_middleware(ObservabilityMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Content-Type",
            "Authorization",
            "Idempotency-Key",
            "X-Correlation-ID",
            "X-Cognito-Id-Token",
        ],
        expose_headers=["X-Correlation-ID"],
    )
    application.include_router(health.router)
    application.include_router(auth.router)
    if settings.auth_provider == "local":
        from app.api.routes import local_auth

        application.include_router(local_auth.router)
    application.include_router(users.router)
    application.include_router(events.router)
    application.include_router(bookings.router)
    application.include_router(companies.router)
    application.include_router(profiles.router)
    application.include_router(recommendations.router)
    application.include_router(reviews.router)
    application.include_router(favorites.router)
    seed_local_data()
    return application


app = create_app()

# Adaptador para AWS Lambda / API Gateway HTTP API (template.yaml -> app.main.handler).
# Si Mangum no está instalado (por ejemplo, en desarrollo local) la API sigue funcionando con uvicorn.
try:
    from mangum import Mangum

    handler = Mangum(app, lifespan="off")
except ImportError:  # pragma: no cover
    handler = None
