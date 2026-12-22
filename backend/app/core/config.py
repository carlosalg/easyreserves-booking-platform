import os
from dataclasses import dataclass


def _cors_origins() -> tuple[str, ...]:
    """Orígenes permitidos para el frontend.

    Son valores de configuración, no credenciales. En producción la lista debe
    venir del entorno del despliegue y limitarse al dominio real.
    """

    raw = os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://127.0.0.1:4173",
    )
    return tuple(origin.strip() for origin in raw.split(",") if origin.strip())


def _required_scopes() -> tuple[str, ...]:
    raw = os.getenv("COGNITO_REQUIRED_SCOPES", "openid")
    return tuple(scope.strip() for scope in raw.split(",") if scope.strip())


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _bool_env(name: str, default: bool) -> bool:
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    return default


@dataclass(frozen=True)
class Settings:
    """Configuración leída del entorno.

    Los ambientes se separan por variables. `local` usa un proveedor de
    autenticación de desarrollo; `staging` y `production` solo admiten
    Cognito. No hay credenciales ni identificadores productivos en el
    repositorio.
    """

    app_name: str = "EasyReserves API"
    app_version: str = "0.6.0"
    # El valor por defecto es fail-closed: sin configuración explícita no se
    # habilita el proveedor local. El archivo .env.local.example activa local.
    environment: str = os.getenv("APP_ENV", "production")
    auth_provider: str = os.getenv("AUTH_PROVIDER", "cognito")
    cors_origins: tuple[str, ...] = _cors_origins()
    cognito_region: str = os.getenv("COGNITO_REGION", "")
    cognito_user_pool_id: str = os.getenv("COGNITO_USER_POOL_ID", "")
    cognito_app_client_id: str = os.getenv("COGNITO_APP_CLIENT_ID", "")
    cognito_required_scopes: tuple[str, ...] = _required_scopes()
    local_auth_ttl_minutes: int = _int_env("LOCAL_AUTH_TTL_MINUTES", 480)
    local_auth_secret: str = os.getenv("LOCAL_AUTH_SECRET", "")
    local_auth_secret_file: str = os.getenv("LOCAL_AUTH_SECRET_FILE", "")
    persistence_provider: str = os.getenv(
        "PERSISTENCE_PROVIDER",
        "sqlite" if os.getenv("APP_ENV", "production") == "local" else "dynamodb",
    )
    sqlite_path: str = os.getenv("SQLITE_PATH", ".local/easyreserves.sqlite3")
    sqlite_busy_timeout_ms: int = _int_env("SQLITE_BUSY_TIMEOUT_MS", 5000)
    idempotency_ttl_hours: int = _int_env("IDEMPOTENCY_TTL_HOURS", 24)
    cancellation_cutoff_hours: int = _int_env("CANCELLATION_CUTOFF_HOURS", 24)
    attendance_open_minutes_before: int = _int_env(
        "ATTENDANCE_OPEN_MINUTES_BEFORE", 120
    )
    notification_provider: str = os.getenv("NOTIFICATION_PROVIDER", "")
    notification_max_attempts: int = _int_env(
        "NOTIFICATION_MAX_ATTEMPTS", 5
    )
    notification_retry_base_seconds: int = _int_env(
        "NOTIFICATION_RETRY_BASE_SECONDS", 30
    )
    notification_retry_max_seconds: int = _int_env(
        "NOTIFICATION_RETRY_MAX_SECONDS", 3600
    )
    notification_processing_lease_seconds: int = _int_env(
        "NOTIFICATION_PROCESSING_LEASE_SECONDS", 300
    )
    notification_batch_size: int = _int_env(
        "NOTIFICATION_BATCH_SIZE", 20
    )
    notification_aws_enabled: bool = _bool_env(
        "NOTIFICATION_AWS_ENABLED", False
    )
    notification_aws_region: str = os.getenv(
        "NOTIFICATION_AWS_REGION", os.getenv("AWS_REGION", "")
    )
    notification_aws_sender: str = os.getenv(
        "NOTIFICATION_AWS_SENDER", ""
    )
    service_name: str = os.getenv("SERVICE_NAME", "easyreserves-api")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    log_format: str = os.getenv("LOG_FORMAT", "")
    metrics_provider: str = os.getenv("METRICS_PROVIDER", "")
    metrics_enabled: bool = _bool_env("METRICS_ENABLED", True)
    health_check_enabled: bool = _bool_env("HEALTH_CHECK_ENABLED", True)
    health_check_timeout_seconds: int = _int_env(
        "HEALTH_CHECK_TIMEOUT_SECONDS", 2
    )
    cloudwatch_enabled: bool = _bool_env("CLOUDWATCH_ENABLED", False)
    cloudwatch_namespace: str = os.getenv(
        "CLOUDWATCH_NAMESPACE", "EasyReserves"
    )
    dynamodb_table_name: str = os.getenv("DYNAMODB_TABLE_NAME", "")
    dynamodb_endpoint_url: str = os.getenv("DYNAMODB_ENDPOINT_URL", "")
    aws_region: str = os.getenv("AWS_REGION", os.getenv("COGNITO_REGION", ""))

    def __post_init__(self) -> None:
        if not self.notification_provider:
            object.__setattr__(
                self,
                "notification_provider",
                "local" if self.environment == "local" else "aws",
            )
        if not self.log_format:
            object.__setattr__(
                self,
                "log_format",
                "text" if self.environment == "local" else "json",
            )
        if not self.metrics_provider:
            object.__setattr__(
                self,
                "metrics_provider",
                "local" if self.environment == "local" else "cloudwatch",
            )

    @property
    def auth_configured(self) -> bool:
        return bool(
            self.cognito_region
            and self.cognito_user_pool_id
            and self.cognito_app_client_id
        )

    @property
    def is_local_development(self) -> bool:
        return self.environment == "local" and self.auth_provider == "local"

    @property
    def cognito_issuer(self) -> str:
        return (
            f"https://cognito-idp.{self.cognito_region}.amazonaws.com/"
            f"{self.cognito_user_pool_id}"
        )

    @property
    def cognito_jwks_url(self) -> str:
        return f"{self.cognito_issuer}/.well-known/jwks.json"

    def validate(self) -> None:
        """Falla de forma segura ante una combinación de ambientes inválida."""

        if self.environment not in {"local", "staging", "production"}:
            raise RuntimeError(
                "APP_ENV debe ser local, staging o production; "
                f"valor recibido: {self.environment!r}"
            )
        if self.auth_provider not in {"local", "cognito"}:
            raise RuntimeError(
                "AUTH_PROVIDER debe ser local o cognito; "
                f"valor recibido: {self.auth_provider!r}"
            )
        if self.auth_provider == "local" and self.environment != "local":
            raise RuntimeError(
                "AUTH_PROVIDER=local solo se permite con APP_ENV=local. "
                "Staging y production deben usar Cognito."
            )
        if self.auth_provider == "cognito" and not self.auth_configured:
            raise RuntimeError(
                "AUTH_PROVIDER=cognito requiere COGNITO_REGION, "
                "COGNITO_USER_POOL_ID y COGNITO_APP_CLIENT_ID."
            )
        if self.auth_provider == "local" and self.local_auth_ttl_minutes <= 0:
            raise RuntimeError("LOCAL_AUTH_TTL_MINUTES debe ser mayor que cero.")
        if self.persistence_provider not in {"sqlite", "dynamodb"}:
            raise RuntimeError(
                "PERSISTENCE_PROVIDER debe ser sqlite o dynamodb; "
                f"valor recibido: {self.persistence_provider!r}"
            )
        if self.persistence_provider == "sqlite" and self.environment != "local":
            raise RuntimeError(
                "PERSISTENCE_PROVIDER=sqlite solo se permite con APP_ENV=local."
            )
        if self.persistence_provider == "dynamodb" and not self.dynamodb_table_name:
            raise RuntimeError(
                "PERSISTENCE_PROVIDER=dynamodb requiere DYNAMODB_TABLE_NAME."
            )
        if self.persistence_provider == "dynamodb" and not self.aws_region:
            raise RuntimeError(
                "PERSISTENCE_PROVIDER=dynamodb requiere AWS_REGION."
            )
        if self.persistence_provider == "sqlite" and not self.sqlite_path:
            raise RuntimeError("SQLITE_PATH no puede quedar vacío.")
        if self.persistence_provider == "sqlite" and self.sqlite_busy_timeout_ms <= 0:
            raise RuntimeError("SQLITE_BUSY_TIMEOUT_MS debe ser mayor que cero.")
        if not 1 <= self.idempotency_ttl_hours <= 168:
            raise RuntimeError("IDEMPOTENCY_TTL_HOURS debe estar entre 1 y 168.")
        if not 0 <= self.cancellation_cutoff_hours <= 168:
            raise RuntimeError(
                "CANCELLATION_CUTOFF_HOURS debe estar entre 0 y 168."
            )
        if not 0 <= self.attendance_open_minutes_before <= 10080:
            raise RuntimeError(
                "ATTENDANCE_OPEN_MINUTES_BEFORE debe estar entre 0 y 10080."
            )
        if self.notification_provider not in {"local", "aws"}:
            raise RuntimeError(
                "NOTIFICATION_PROVIDER debe ser local o aws; "
                f"valor recibido: {self.notification_provider!r}"
            )
        if (
            self.environment != "local"
            and self.notification_provider == "local"
        ):
            raise RuntimeError(
                "NOTIFICATION_PROVIDER=local solo se permite con APP_ENV=local."
            )
        if not 1 <= self.notification_max_attempts <= 20:
            raise RuntimeError(
                "NOTIFICATION_MAX_ATTEMPTS debe estar entre 1 y 20."
            )
        if not 1 <= self.notification_retry_base_seconds <= 3600:
            raise RuntimeError(
                "NOTIFICATION_RETRY_BASE_SECONDS debe estar entre 1 y 3600."
            )
        if not 1 <= self.notification_retry_max_seconds <= 86400:
            raise RuntimeError(
                "NOTIFICATION_RETRY_MAX_SECONDS debe estar entre 1 y 86400."
            )
        if (
            self.notification_retry_base_seconds
            > self.notification_retry_max_seconds
        ):
            raise RuntimeError(
                "NOTIFICATION_RETRY_BASE_SECONDS no puede superar "
                "NOTIFICATION_RETRY_MAX_SECONDS."
            )
        if not 30 <= self.notification_processing_lease_seconds <= 3600:
            raise RuntimeError(
                "NOTIFICATION_PROCESSING_LEASE_SECONDS debe estar entre "
                "30 y 3600."
            )
        if not 1 <= self.notification_batch_size <= 100:
            raise RuntimeError(
                "NOTIFICATION_BATCH_SIZE debe estar entre 1 y 100."
            )
        if self.notification_provider == "aws" and self.notification_aws_enabled:
            if not self.notification_aws_region:
                raise RuntimeError(
                    "NOTIFICATION_AWS_ENABLED requiere "
                    "NOTIFICATION_AWS_REGION o AWS_REGION."
                )
            if not self.notification_aws_sender:
                raise RuntimeError(
                    "NOTIFICATION_AWS_ENABLED requiere "
                    "NOTIFICATION_AWS_SENDER."
                )
        if self.log_level.upper() not in {
            "DEBUG",
            "INFO",
            "WARNING",
            "ERROR",
            "CRITICAL",
        }:
            raise RuntimeError(
                "LOG_LEVEL debe ser DEBUG, INFO, WARNING, ERROR o CRITICAL."
            )
        if self.log_format not in {"text", "json"}:
            raise RuntimeError("LOG_FORMAT debe ser text o json.")
        if self.metrics_provider not in {"local", "cloudwatch"}:
            raise RuntimeError(
                "METRICS_PROVIDER debe ser local o cloudwatch."
            )
        if self.environment != "local" and self.metrics_provider == "local":
            raise RuntimeError(
                "METRICS_PROVIDER=local solo se permite con APP_ENV=local."
            )
        if self.cloudwatch_enabled and self.environment == "local":
            raise RuntimeError(
                "CLOUDWATCH_ENABLED no se permite con APP_ENV=local."
            )
        if self.cloudwatch_enabled and self.metrics_provider != "cloudwatch":
            raise RuntimeError(
                "CLOUDWATCH_ENABLED requiere METRICS_PROVIDER=cloudwatch."
            )
        if not self.cloudwatch_namespace.strip():
            raise RuntimeError("CLOUDWATCH_NAMESPACE no puede quedar vacío.")
        if not 1 <= self.health_check_timeout_seconds <= 30:
            raise RuntimeError(
                "HEALTH_CHECK_TIMEOUT_SECONDS debe estar entre 1 y 30."
            )
        if not self.service_name.strip():
            raise RuntimeError("SERVICE_NAME no puede quedar vacío.")


settings = Settings()
