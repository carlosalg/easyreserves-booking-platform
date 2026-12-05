from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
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


def create_app() -> FastAPI:
    application = FastAPI(title=settings.app_name, version=settings.app_version)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
    )
    application.include_router(health.router)
    application.include_router(users.router)
    application.include_router(events.router)
    application.include_router(bookings.router)
    application.include_router(companies.router)
    application.include_router(profiles.router)
    application.include_router(recommendations.router)
    application.include_router(reviews.router)
    application.include_router(favorites.router)
    return application


app = create_app()

# Adaptador para AWS Lambda / API Gateway HTTP API (template.yaml -> app.main.handler).
# Si Mangum no está instalado (por ejemplo, en desarrollo local) la API sigue funcionando con uvicorn.
try:
    from mangum import Mangum

    handler = Mangum(app, lifespan="off")
except ImportError:  # pragma: no cover
    handler = None
