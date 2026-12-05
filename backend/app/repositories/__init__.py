"""Acceso a datos. Hoy es memoria; la interfaz permite sustituirlo por DynamoDB."""

from app.repositories.memory import InMemoryStore

users_repo = InMemoryStore()
events_repo = InMemoryStore()
bookings_repo = InMemoryStore()
ledger_repo = InMemoryStore()

__all__ = ["InMemoryStore", "users_repo", "events_repo", "bookings_repo", "ledger_repo"]
