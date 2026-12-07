from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol

from app.core.config import Settings, settings

logger = logging.getLogger(__name__)

_FORBIDDEN_DIMENSIONS = {
    "correlation_id",
    "email",
    "recipient_email",
    "user_id",
    "owner_id",
    "booking_id",
    "event_id",
}


def safe_labels(labels: dict[str, str] | None) -> dict[str, str]:
    if not labels:
        return {}
    return {
        key: str(value)
        for key, value in labels.items()
        if key not in _FORBIDDEN_DIMENSIONS
    }


class MetricsProvider(Protocol):
    def increment(
        self, name: str, value: float = 1, labels: dict[str, str] | None = None
    ) -> None: ...
    def observe(
        self, name: str, value: float, labels: dict[str, str] | None = None
    ) -> None: ...
    def gauge(
        self, name: str, value: float, labels: dict[str, str] | None = None
    ) -> None: ...


class NoopMetricsProvider:
    def increment(
        self, name: str, value: float = 1, labels: dict[str, str] | None = None
    ) -> None:
        del name, value, labels

    def observe(
        self, name: str, value: float, labels: dict[str, str] | None = None
    ) -> None:
        del name, value, labels

    def gauge(
        self, name: str, value: float, labels: dict[str, str] | None = None
    ) -> None:
        del name, value, labels


@dataclass
class MetricValue:
    count: int = 0
    total: float = 0
    last: float = 0


class LocalMetricsProvider:
    """Proveedor en memoria para desarrollo y pruebas."""

    def __init__(self) -> None:
        self.counters: dict[tuple[str, tuple[tuple[str, str], ...]], float] = {}
        self.durations: dict[tuple[str, tuple[tuple[str, str], ...]], MetricValue] = {}
        self.gauges: dict[tuple[str, tuple[tuple[str, str], ...]], float] = {}

    @staticmethod
    def _key(
        name: str, labels: dict[str, str] | None
    ) -> tuple[str, tuple[tuple[str, str], ...]]:
        return name, tuple(sorted(safe_labels(labels).items()))

    def increment(
        self, name: str, value: float = 1, labels: dict[str, str] | None = None
    ) -> None:
        key = self._key(name, labels)
        self.counters[key] = self.counters.get(key, 0) + value

    def observe(
        self, name: str, value: float, labels: dict[str, str] | None = None
    ) -> None:
        key = self._key(name, labels)
        current = self.durations.setdefault(key, MetricValue())
        current.count += 1
        current.total += value
        current.last = value

    def gauge(
        self, name: str, value: float, labels: dict[str, str] | None = None
    ) -> None:
        self.gauges[self._key(name, labels)] = value

    def reset(self) -> None:
        self.counters.clear()
        self.durations.clear()
        self.gauges.clear()

    def snapshot(self) -> dict[str, object]:
        return {
            "counters": {
                f"{name}|{labels}": value
                for (name, labels), value in self.counters.items()
            },
            "durations": {
                f"{name}|{labels}": {
                    "count": value.count,
                    "total": value.total,
                    "last": value.last,
                }
                for (name, labels), value in self.durations.items()
            },
            "gauges": {
                f"{name}|{labels}": value
                for (name, labels), value in self.gauges.items()
            },
        }


class CloudWatchMetricsProvider:
    """Adaptador CloudWatch preparado, sin llamadas si está deshabilitado."""

    def __init__(
        self,
        *,
        enabled: bool,
        namespace: str,
        region: str,
    ) -> None:
        self._enabled = enabled
        self._namespace = namespace
        self._region = region
        self._client = None

    def _put(self, name: str, value: float, unit: str, labels: dict[str, str] | None) -> None:
        if not self._enabled:
            return
        try:
            if self._client is None:
                import boto3

                self._client = boto3.client("cloudwatch", region_name=self._region)
            dimensions = [
                {"Name": key, "Value": dimension_value}
                for key, dimension_value in safe_labels(labels).items()
            ]
            self._client.put_metric_data(
                Namespace=self._namespace,
                MetricData=[
                    {
                        "MetricName": name,
                        "Value": value,
                        "Unit": unit,
                        "Dimensions": dimensions,
                    }
                ],
            )
        except Exception:
            logger.warning("No se pudo publicar la métrica %s", name)

    def increment(
        self, name: str, value: float = 1, labels: dict[str, str] | None = None
    ) -> None:
        self._put(name, value, "Count", labels)

    def observe(
        self, name: str, value: float, labels: dict[str, str] | None = None
    ) -> None:
        self._put(name, value, "Milliseconds", labels)

    def gauge(
        self, name: str, value: float, labels: dict[str, str] | None = None
    ) -> None:
        self._put(name, value, "Count", labels)


class Metrics:
    def __init__(
        self,
        provider: MetricsProvider,
        *,
        enabled: bool = True,
    ) -> None:
        self._provider = provider
        self._enabled = enabled

    def increment(
        self, name: str, value: float = 1, labels: dict[str, str] | None = None
    ) -> None:
        self._call("increment", name, value, labels)

    def observe(
        self, name: str, value: float, labels: dict[str, str] | None = None
    ) -> None:
        self._call("observe", name, value, labels)

    def gauge(
        self, name: str, value: float, labels: dict[str, str] | None = None
    ) -> None:
        self._call("gauge", name, value, labels)

    def _call(
        self,
        method: str,
        name: str,
        value: float,
        labels: dict[str, str] | None,
    ) -> None:
        if not self._enabled:
            return
        try:
            getattr(self._provider, method)(name, value, labels)
        except Exception:
            logger.warning("No se pudo registrar la métrica %s", name)

    def reset(self) -> None:
        reset = getattr(self._provider, "reset", None)
        if callable(reset):
            try:
                reset()
            except Exception:
                logger.warning("No se pudo reiniciar el proveedor de métricas")

    def snapshot(self) -> dict[str, object] | None:
        snapshot = getattr(self._provider, "snapshot", None)
        if callable(snapshot):
            return snapshot()
        return None


def build_metrics(config: Settings = settings) -> Metrics:
    if not config.metrics_enabled:
        return Metrics(NoopMetricsProvider(), enabled=False)
    if config.metrics_provider == "local":
        return Metrics(LocalMetricsProvider())
    if config.metrics_provider == "cloudwatch":
        return Metrics(
            CloudWatchMetricsProvider(
                enabled=config.cloudwatch_enabled,
                namespace=config.cloudwatch_namespace,
                region=config.aws_region,
            )
        )
    return Metrics(NoopMetricsProvider(), enabled=False)


metrics = build_metrics()
