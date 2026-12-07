from dataclasses import dataclass
from typing import Protocol

from app.core.config import Settings, settings
from app.core.datetime import utc_now


class NotificationTemporaryError(RuntimeError):
    """Fallo recuperable; el procesador puede reintentar."""


class NotificationPermanentError(RuntimeError):
    """Fallo definitivo; no se reintenta."""


@dataclass(frozen=True)
class DeliveryResult:
    provider_message_id: str | None
    delivered_at: str


class NotificationProvider(Protocol):
    def send(self, notification: dict) -> DeliveryResult: ...


class LocalNotificationProvider:
    """Proveedor sin red: registra la entrega en el Outbox."""

    def send(self, notification: dict) -> DeliveryResult:
        if not notification.get("recipient_email"):
            raise NotificationPermanentError("Destinatario sin correo")
        return DeliveryResult(
            provider_message_id=f"local:{notification['id']}",
            delivered_at=utc_now().isoformat(),
        )


class AwsNotificationProvider:
    """Adaptador SES preparado, deshabilitado por defecto.

    No se importa boto3 hasta que se construye el cliente y no se llama a SES
    si `enabled` es falso. Las credenciales quedan en la cadena estándar de
    AWS, nunca en el repositorio.
    """

    def __init__(
        self,
        *,
        enabled: bool,
        region: str,
        sender: str,
    ) -> None:
        self._enabled = enabled
        self._region = region
        self._sender = sender

    def send(self, notification: dict) -> DeliveryResult:
        if not self._enabled:
            raise NotificationPermanentError(
                "El proveedor AWS está deshabilitado en este ambiente."
            )
        recipient = notification.get("recipient_email")
        if not recipient:
            raise NotificationPermanentError("Destinatario sin correo")
        if not self._region or not self._sender:
            raise NotificationPermanentError(
                "El proveedor AWS requiere región y remitente."
            )
        try:
            import boto3

            client = boto3.client("ses", region_name=self._region)
            payload = notification.get("payload") or {}
            response = client.send_email(
                Source=self._sender,
                Destination={"ToAddresses": [recipient]},
                Message={
                    "Subject": {
                        "Data": str(payload.get("subject", "EasyReserves"))
                    },
                    "Body": {
                        "Text": {
                            "Data": str(payload.get("body", "")),
                        }
                    },
                },
            )
        except Exception as error:
            try:
                from botocore.exceptions import ClientError
            except ImportError:
                ClientError = ()  # type: ignore[assignment,misc]
            if ClientError and isinstance(error, ClientError):
                code = error.response.get("Error", {}).get("Code", "")
                if code in {
                    "MessageRejected",
                    "MailFromDomainNotVerified",
                    "ConfigurationSetDoesNotExist",
                }:
                    raise NotificationPermanentError(
                        "SES rechazó la notificación de forma definitiva."
                    ) from error
            raise NotificationTemporaryError(
                "No se pudo entregar la notificación por SES."
            ) from error
        return DeliveryResult(
            provider_message_id=response.get("MessageId"),
            delivered_at=utc_now().isoformat(),
        )


def build_provider(config: Settings = settings) -> NotificationProvider:
    if config.notification_provider == "local":
        return LocalNotificationProvider()
    if config.notification_provider == "aws":
        return AwsNotificationProvider(
            enabled=config.notification_aws_enabled,
            region=config.notification_aws_region,
            sender=config.notification_aws_sender,
        )
    raise RuntimeError(
        f"Proveedor de notificaciones desconocido: {config.notification_provider!r}"
    )
