"""Selección central del proveedor de persistencia."""

from app.core.config import Settings, settings
from app.repositories.base import Repositories
from app.repositories.dynamodb import DynamoRepositories
from app.repositories.sqlite import SqliteRepositories


def build_repositories(config: Settings = settings) -> Repositories:
    config.validate()
    if config.persistence_provider == "sqlite":
        local = SqliteRepositories(
            config.sqlite_path,
            busy_timeout_ms=config.sqlite_busy_timeout_ms,
        )
        return Repositories(
            users=local.users,
            events=local.events,
            bookings=local.bookings,
            ledger=local.ledger,
            reviews=local.reviews,
            favorites=local.favorites,
            audit=local.audit,
            idempotency=local.idempotency,
            notifications=local.notifications,
            health=local.health,
            transaction=local.transaction,
        )
    remote = DynamoRepositories(
        config.dynamodb_table_name,
        config.aws_region,
        config.dynamodb_endpoint_url or None,
    )
    return Repositories(
        users=remote.users,
        events=remote.events,
        bookings=remote.bookings,
        ledger=remote.ledger,
        reviews=remote.reviews,
        favorites=remote.favorites,
        audit=remote.audit,
        idempotency=remote.idempotency,
        notifications=remote.notifications,
        health=remote.health,
        transaction=remote.transaction,
    )


repositories = build_repositories()
users_repo = repositories.users
events_repo = repositories.events
bookings_repo = repositories.bookings
ledger_repo = repositories.ledger
reviews_repo = repositories.reviews
favorites_repo = repositories.favorites
audit_repo = repositories.audit
notifications_repo = repositories.notifications

__all__ = [
    "Repositories",
    "audit_repo",
    "bookings_repo",
    "build_repositories",
    "events_repo",
    "favorites_repo",
    "ledger_repo",
    "notifications_repo",
    "repositories",
    "reviews_repo",
    "users_repo",
]
