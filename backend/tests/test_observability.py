import json
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import main
from app.api.middleware import ObservabilityMiddleware
from app.api.routes import health
from app.core.config import Settings
from app.core.correlation import (
    CORRELATION_HEADER,
    get_correlation_id,
    reset_correlation_id,
    resolve_correlation_id,
    set_correlation_id,
)
from app.core.logging import CorrelationFilter, JsonFormatter
from app.core.metrics import (
    LocalMetricsProvider,
    Metrics,
    safe_labels,
)
from app.repositories import (
    bookings_repo,
    events_repo,
    favorites_repo,
    ledger_repo,
    repositories,
    reviews_repo,
    users_repo,
)
from app.schemas.bookings import BookingIn
from app.schemas.events import EventIn
from app.schemas.users import UserIn
from app.services import bookings as bookings_service
from app.services import events as events_service
from app.services import users as users_service
from app.services.notification_processor import NotificationProcessor
from app.services.notification_providers import LocalNotificationProvider
from app.core.metrics import metrics


@pytest.fixture(autouse=True)
def reset_state():
    users_repo.clear()
    events_repo.clear()
    bookings_repo.clear()
    ledger_repo.clear()
    reviews_repo.clear()
    favorites_repo.clear()
    repositories.idempotency.clear()
    repositories.notifications.clear()
    metrics.reset()


def company(email: str = "obs-company@example.com") -> dict:
    return users_service.create_user(
        UserIn(
            name="Empresa Observabilidad",
            email=email,
            role="COMPANY",
            country="Colombia",
            department="Valle del Cauca",
            city="Cali",
        )
    )


def client(email: str = "obs-client@example.com") -> dict:
    return users_service.create_user(
        UserIn(
            name="Cliente Observabilidad",
            email=email,
            role="CLIENT",
            country="Colombia",
            department="Valle del Cauca",
            city="Cali",
        )
    )


def make_event(owner: dict, capacity: int = 10) -> dict:
    return events_service.create_event(
        EventIn(
            company_id=owner["id"],
            title="Evento observabilidad",
            category="Cultura",
            date=datetime.now(timezone.utc) + timedelta(days=10),
            city="Cali",
            price=100000,
            currency="COP",
            capacity=capacity,
        )
    )


def test_correlation_id_is_generated_and_returned():
    response = TestClient(main.app).get("/health")

    correlation_id = response.headers.get(CORRELATION_HEADER)
    assert correlation_id
    assert len(correlation_id) == 32


def test_valid_external_correlation_id_is_echoed():
    external = "client-correlation-0001"
    response = TestClient(main.app).get(
        "/health", headers={CORRELATION_HEADER: external}
    )

    assert response.headers[CORRELATION_HEADER] == external


def test_invalid_external_correlation_id_is_replaced():
    response = TestClient(main.app).get(
        "/health", headers={CORRELATION_HEADER: "bad"}
    )

    correlation_id = response.headers[CORRELATION_HEADER]
    assert correlation_id != "bad"
    assert len(correlation_id) == 32


def test_correlation_is_isolated_between_concurrent_requests():
    def call(index: int) -> str:
        value = f"concurrent-correlation-{index:04d}"
        response = TestClient(main.app).get(
            "/health", headers={CORRELATION_HEADER: value}
        )
        return response.headers[CORRELATION_HEADER]

    with ThreadPoolExecutor(max_workers=4) as executor:
        values = list(executor.map(call, range(4)))

    assert len(set(values)) == 4


def test_correlation_contextvar_round_trip():
    token = set_correlation_id("context-correlation-01")
    try:
        assert get_correlation_id() == "context-correlation-01"
    finally:
        reset_correlation_id(token)
    assert get_correlation_id() == ""


def test_correlation_validation_limits_and_characters():
    assert resolve_correlation_id("abc") != "abc"
    assert resolve_correlation_id("valid-correlation-01") == "valid-correlation-01"
    assert resolve_correlation_id("a" * 129) != "a" * 129


def test_structured_log_contains_context_and_not_extra_secrets():
    config = Settings(environment="staging")
    record = logging.LogRecord(
        name="app.test",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="fallo de prueba",
        args=(),
        exc_info=None,
    )
    record.token = "secret-token"
    record.correlation_id = "log-correlation-0001"
    record.operation = "booking.create"
    record.duration_ms = 12.5
    record.error_type = "RuntimeError"

    payload = json.loads(JsonFormatter(config).format(record))

    assert payload["level"] == "ERROR"
    assert payload["correlation_id"] == "log-correlation-0001"
    assert payload["operation"] == "booking.create"
    assert payload["duration_ms"] == 12.5
    assert payload["service"]
    assert "secret-token" not in json.dumps(payload)


def test_correlation_filter_injects_context():
    token = set_correlation_id("filter-correlation-01")
    try:
        record = logging.LogRecord(
            name="app.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="ok",
            args=(),
            exc_info=None,
        )
        CorrelationFilter().filter(record)
        assert record.correlation_id == "filter-correlation-01"
    finally:
        reset_correlation_id(token)


def test_metrics_local_counters_durations_and_gauges():
    provider = LocalMetricsProvider()
    client = Metrics(provider)

    client.increment("requests", labels={"method": "GET"})
    client.increment("requests", 2, labels={"method": "GET"})
    client.observe("duration", 10)
    client.gauge("pending", 3)

    snapshot = client.snapshot()
    assert snapshot is not None
    assert snapshot["counters"][f"requests|(('method', 'GET'),)"] == 3
    assert snapshot["durations"][f"duration|()"]["count"] == 1
    assert snapshot["gauges"][f"pending|()"] == 3


def test_metrics_failure_does_not_break_call():
    class FailingProvider:
        def increment(self, name, value=1, labels=None):
            del name, value, labels
            raise RuntimeError("métrica rota")

        def observe(self, name, value, labels=None):
            del name, value, labels
            raise RuntimeError("métrica rota")

        def gauge(self, name, value, labels=None):
            del name, value, labels
            raise RuntimeError("métrica rota")

    safe = Metrics(FailingProvider())
    safe.increment("x")
    safe.observe("y", 1)
    safe.gauge("z", 1)


def test_high_cardinality_labels_are_removed():
    labels = safe_labels(
        {
            "method": "GET",
            "user_id": "user-1",
            "booking_id": "booking-1",
            "correlation_id": "corr-1",
        }
    )
    assert labels == {"method": "GET"}


def test_api_metrics_are_recorded():
    metrics.reset()
    TestClient(main.app).get("/health")
    snapshot = metrics.snapshot()
    assert snapshot is not None
    assert any(key.startswith("api.requests|") for key in snapshot["counters"])


def test_business_metrics_are_recorded():
    owner, customer = company(), client()
    event = make_event(owner)
    bookings_service.create_booking(
        event["id"],
        BookingIn(customer_id=customer["id"], quantity=1),
    )

    snapshot = metrics.snapshot()
    assert snapshot is not None
    assert any(
        key.startswith("bookings.created|") for key in snapshot["counters"]
    )


def test_outbox_metrics_are_recorded():
    owner, customer = company(), client()
    event = make_event(owner)
    booking = bookings_service.create_booking(
        event["id"],
        BookingIn(customer_id=customer["id"], quantity=1),
    )
    metrics.reset()

    processor = NotificationProcessor(
        repositories.notifications,
        LocalNotificationProvider(),
    )
    processor.process_batch()

    snapshot = metrics.snapshot()
    assert snapshot is not None
    assert snapshot["counters"].get("notifications.sent|()", 0) >= 1
    assert "notifications.pending|()" in snapshot["gauges"]


def test_liveness_does_not_depend_on_persistence(monkeypatch):
    monkeypatch.setattr(
        health,
        "repositories",
        SimpleNamespace(
            health=lambda: (_ for _ in ()).throw(RuntimeError("caída"))
        ),
    )
    response = TestClient(main.app).get("/health/live")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_readiness_reports_persistence_ok():
    response = TestClient(main.app).get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"persistence": "ok"},
    }
    assert "sqlite" not in response.text.lower()
    assert "traceback" not in response.text.lower()


def test_readiness_reports_unavailable_without_internal_details(monkeypatch):
    monkeypatch.setattr(
        health,
        "repositories",
        SimpleNamespace(
            health=lambda: (_ for _ in ()).throw(RuntimeError("ruta interna"))
        ),
    )
    response = TestClient(main.app).get("/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert "ruta interna" not in response.text
    assert "traceback" not in response.text.lower()


def test_unhandled_error_returns_correlation_without_stack():
    test_app = FastAPI()
    test_app.add_middleware(ObservabilityMiddleware)

    @test_app.get("/boom")
    def boom():
        raise RuntimeError("detalle interno")

    response = TestClient(test_app, raise_server_exceptions=False).get("/boom")

    assert response.status_code == 500
    assert response.headers.get(CORRELATION_HEADER)
    assert "detalle interno" not in response.text
    assert "traceback" not in response.text.lower()



