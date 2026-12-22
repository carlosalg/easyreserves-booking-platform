import logging
import random
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.core.config import Settings, settings
from app.core.datetime import utc_now
from app.core.metrics import metrics
from app.models.notifications import (
    NOTIFICATION_FAILED,
    NOTIFICATION_RETRY,
)
from app.repositories.base import NotificationRepository
from app.services.notification_providers import (
    NotificationPermanentError,
    NotificationProvider,
    NotificationTemporaryError,
)

logger = logging.getLogger(__name__)


@dataclass
class NotificationProcessStats:
    scanned: int = 0
    claimed: int = 0
    sent: int = 0
    retried: int = 0
    failed: int = 0
    skipped: int = 0


class NotificationProcessor:
    def __init__(
        self,
        repository: NotificationRepository,
        provider: NotificationProvider,
        config: Settings = settings,
    ) -> None:
        self._repository = repository
        self._provider = provider
        self._config = config

    def retry_delay_seconds(self, attempts: int) -> int:
        base = max(1, self._config.notification_retry_base_seconds)
        maximum = max(base, self._config.notification_retry_max_seconds)
        exponent = max(0, attempts - 1)
        raw = min(base * (2**exponent), maximum)
        jitter = raw * random.uniform(0.9, 1.1)
        return max(1, min(maximum, round(jitter)))

    def process_batch(self, limit: int | None = None) -> NotificationProcessStats:
        batch_size = limit or self._config.notification_batch_size
        now = utc_now()
        due = self._repository.list_due(now.isoformat(), batch_size)
        stats = NotificationProcessStats(scanned=len(due))
        for candidate in due:
            claimed = self._repository.claim(
                candidate["id"],
                now.isoformat(),
                (now + timedelta(
                    seconds=self._config.notification_processing_lease_seconds
                )).isoformat(),
            )
            if claimed is None:
                stats.skipped += 1
                continue
            stats.claimed += 1
            try:
                result = self._provider.send(claimed)
            except NotificationPermanentError as error:
                updated = self._repository.mark_failed(
                    claimed["id"],
                    int(claimed["version"]),
                    str(error),
                )
                if updated is not None:
                    stats.failed += 1
                    logger.error(
                        "notification_failed",
                        extra={
                            "operation": "notification.delivery",
                            "notification_id": claimed["id"],
                            "error_type": type(error).__name__,
                        },
                    )
                else:
                    stats.skipped += 1
            except Exception as error:
                if not isinstance(error, NotificationTemporaryError):
                    logger.warning(
                        "notificación %s falló de forma inesperada",
                        claimed["id"],
                    )
                delay = self.retry_delay_seconds(int(claimed["attempts"]))
                next_attempt = (utc_now() + timedelta(seconds=delay)).isoformat()
                updated = self._repository.mark_retry(
                    claimed["id"],
                    int(claimed["version"]),
                    str(error) or "Error temporal de entrega",
                    next_attempt,
                )
                if updated is None:
                    stats.skipped += 1
                elif updated["status"] == NOTIFICATION_FAILED:
                    stats.failed += 1
                    logger.error(
                        "notification_failed",
                        extra={
                            "operation": "notification.delivery",
                            "notification_id": claimed["id"],
                            "error_type": type(error).__name__,
                        },
                    )
                elif updated["status"] == NOTIFICATION_RETRY:
                    stats.retried += 1
                    logger.warning(
                        "notification_retry",
                        extra={
                            "operation": "notification.delivery",
                            "notification_id": claimed["id"],
                            "error_type": type(error).__name__,
                        },
                    )
                else:
                    stats.failed += 1
            else:
                updated = self._repository.mark_sent(
                    claimed["id"],
                    int(claimed["version"]),
                    result.delivered_at,
                    result.provider_message_id,
                )
                if updated is None:
                    stats.skipped += 1
                else:
                    stats.sent += 1
                    logger.info(
                        "notification_sent",
                        extra={
                            "operation": "notification.delivery",
                            "notification_id": claimed["id"],
                        },
                    )
        self._record_metrics(stats)
        return stats

    def _record_metrics(self, stats: NotificationProcessStats) -> None:
        try:
            metrics.increment("notifications.scanned", stats.scanned)
            metrics.increment("notifications.claimed", stats.claimed)
            metrics.increment("notifications.sent", stats.sent)
            metrics.increment("notifications.retry", stats.retried)
            metrics.increment("notifications.failed", stats.failed)
            metrics.increment("notifications.skipped", stats.skipped)
            stats_method = getattr(self._repository, "stats", None)
            if not callable(stats_method):
                return
            now = utc_now()
            outbox = stats_method(now.isoformat())
            metrics.gauge("notifications.pending", outbox.get("pending", 0))
            metrics.gauge("notifications.retry_backlog", outbox.get("retry", 0))
            metrics.gauge("notifications.failed_total", outbox.get("failed", 0))
            metrics.gauge(
                "notifications.processing_expired",
                outbox.get("processing_expired", 0),
            )
            oldest = outbox.get("oldest_pending_at")
            if oldest:
                age = (now - datetime.fromisoformat(oldest)).total_seconds()
                metrics.gauge("notifications.oldest_pending_age_seconds", age)
        except Exception:
            # La observabilidad no debe romper el procesamiento.
            logger.warning("No se pudieron registrar métricas del Outbox")

    def process_all(self, limit: int | None = None) -> NotificationProcessStats:
        """Procesa un lote; no es un daemon ni un cron."""
        return self.process_batch(limit)
