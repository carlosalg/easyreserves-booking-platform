import os
from dataclasses import dataclass


def _cors_origins() -> tuple[str, ...]:
    """Orígenes permitidos para el frontend local.

    Son valores de desarrollo, no credenciales. En producción la lista debe
    venir del entorno del despliegue y limitarse al dominio real.
    """

    raw = os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://127.0.0.1:4173",
    )
    return tuple(origin.strip() for origin in raw.split(",") if origin.strip())


@dataclass(frozen=True)
class Settings:
    """Configuración leída del entorno.

    El prototipo no necesita secretos para arrancar. Cuando se integren Cognito,
    DynamoDB y S3, sus identificadores y credenciales se añadirán aquí y se
    documentarán en .env.example, nunca en el repositorio.
    """

    app_name: str = "EasyReserves API"
    app_version: str = "0.4.0"
    environment: str = os.getenv("APP_ENV", "prototype")
    cors_origins: tuple[str, ...] = _cors_origins()


settings = Settings()
