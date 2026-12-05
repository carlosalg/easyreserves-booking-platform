import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Configuración leída del entorno.

    El prototipo no necesita secretos para arrancar. Cuando se integren Cognito,
    DynamoDB y S3, sus identificadores y credenciales se añadirán aquí y se
    documentarán en .env.example, nunca en el repositorio.
    """

    app_name: str = "EasyReserves API"
    app_version: str = "0.3.0"
    environment: str = os.getenv("APP_ENV", "prototype")


settings = Settings()
