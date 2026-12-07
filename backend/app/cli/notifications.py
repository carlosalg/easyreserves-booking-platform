import argparse
import json
import sys

from app.repositories import repositories
from app.services.notification_processor import NotificationProcessor
from app.services.notification_providers import build_provider


def _list_notifications(owner_id: str, limit: int) -> int:
    records = repositories.notifications.list_for_owner(owner_id, limit)
    for record in records:
        print(
            json.dumps(
                {
                    "id": record["id"],
                    "type": record["type"],
                    "status": record["status"],
                    "reference_type": record["reference_type"],
                    "reference_id": record["reference_id"],
                    "attempts": record["attempts"],
                    "max_attempts": record["max_attempts"],
                    "next_attempt_at": record["next_attempt_at"],
                    "sent_at": record.get("sent_at"),
                    "last_error": record.get("last_error"),
                },
                ensure_ascii=False,
            )
        )
    return 0


def _process(limit: int | None) -> int:
    processor = NotificationProcessor(
        repositories.notifications,
        build_provider(),
    )
    stats = processor.process_batch(limit)
    print(
        json.dumps(
            {
                "scanned": stats.scanned,
                "claimed": stats.claimed,
                "sent": stats.sent,
                "retried": stats.retried,
                "failed": stats.failed,
                "skipped": stats.skipped,
            },
            ensure_ascii=False,
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Procesa y consulta el Outbox de notificaciones."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list", help="Lista por destinatario.")
    list_parser.add_argument("--owner-id", required=True)
    list_parser.add_argument("--limit", type=int, default=20)

    process_parser = subparsers.add_parser(
        "process", help="Procesa un lote de notificaciones pendientes."
    )
    process_parser.add_argument("--limit", type=int, default=None)

    args = parser.parse_args(argv)
    if args.command == "list":
        return _list_notifications(args.owner_id, max(1, min(100, args.limit)))
    if args.command == "process":
        limit = None
        if args.limit is not None:
            limit = max(1, min(100, args.limit))
        return _process(limit)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
