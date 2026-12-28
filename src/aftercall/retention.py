"""Automated retention. Periods are placeholders pending Records Manager review (REVIEW_NEEDED R-09)."""

from datetime import datetime, timedelta
from typing import Any

# shortcut: placeholder periods; confirm each against NHS Records Management Code of Practice 2021.
RETENTION = {
    "call_audio": timedelta(days=30),
    "conversation_turns": timedelta(days=365 * 8),  # forms part of GP/adult health record: REVIEW
    "telemetry": timedelta(days=90),
    "idempotency_keys": timedelta(days=7),
    "audit_events": timedelta(days=365 * 8),
}


def purge(records: list[dict[str, Any]], kind: str, now: datetime) -> tuple[list[dict[str, Any]], int]:
    """Returns (kept, purged_count). Records need a 'created_at' datetime."""
    cutoff = now - RETENTION[kind]
    kept = [r for r in records if r["created_at"] >= cutoff]
    return kept, len(records) - len(kept)
