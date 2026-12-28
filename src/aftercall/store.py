"""Durable store for call results, handover claims and the audit log, shared by every API process.

DATABASE_URL picks the database (postgresql+psycopg://... in production). Unset, it is an in-memory SQLite
database, private to the process, for tests and the local demo.
"""

import json
import os
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    delete,
    insert,
    select,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import QueuePool

from aftercall.dialogue.agent import CallResult

meta = MetaData()
calls_t = Table("calls", meta, Column("call_id", String(64), primary_key=True),
                Column("patient_ref", String(32), nullable=False, index=True),
                Column("result", Text, nullable=False),  # CallResult as JSON
                Column("updated_at", DateTime(timezone=True), nullable=False, index=True))
claims_t = Table("claims", meta, Column("call_id", String(64), primary_key=True),  # the key makes a claim atomic
                 Column("staff_name", String(120), nullable=False),
                 Column("at", DateTime(timezone=True), nullable=False))
audit_t = Table("audit", meta, Column("id", Integer, primary_key=True, autoincrement=True),
                Column("action", String(40), nullable=False), Column("patient_ref", String(32), index=True),
                Column("detail", Text, nullable=False), Column("at", DateTime(timezone=True), nullable=False))


class AlreadyClaimed(Exception):
    def __init__(self, staff_name: str) -> None:
        self.staff_name = staff_name


def _utc(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=UTC)  # SQLite hands back naive datetimes


class Store:
    def __init__(self, url: str | None = None) -> None:
        url = url or os.environ.get("DATABASE_URL") or "sqlite://"
        memory = url in ("sqlite://", "sqlite:///:memory:")
        # In memory there is only one connection, so requests take turns with it; sharing it between threads fails.
        self.engine = create_engine(url, poolclass=QueuePool, pool_size=1, max_overflow=0,
                                    connect_args={"check_same_thread": False}) if memory else create_engine(url)
        meta.create_all(self.engine)  # shortcut: create_all, no migrations; add Alembic before the schema changes

    # Save the call
    def save_call(self, patient_ref: str, result: CallResult) -> None:
        row = {"patient_ref": patient_ref, "result": result.model_dump_json(), "updated_at": datetime.now(UTC)}
        with self.engine.begin() as db:
            old = db.execute(select(calls_t.c.result).where(calls_t.c.call_id == result.call_id)).scalar()
            before = CallResult.model_validate_json(old).handover if old else None
            if before and result.handover and result.handover.priority < before.priority:  # "P1" < "P3"
                # Got more urgent after someone claimed it: back in the queue, so a new emergency is never hidden.
                db.execute(delete(claims_t).where(claims_t.c.call_id == result.call_id))
            if not db.execute(update(calls_t).where(calls_t.c.call_id == result.call_id).values(**row)).rowcount:
                db.execute(insert(calls_t).values(call_id=result.call_id, **row))

    def calls(self) -> list[tuple[str, CallResult]]:
        """Newest first."""
        with self.engine.connect() as db:
            rows = db.execute(select(calls_t.c.patient_ref, calls_t.c.result)
                              .order_by(calls_t.c.updated_at.desc())).all()
        return [(str(ref), CallResult.model_validate_json(str(js))) for ref, js in rows]

    # Staff take it
    def claim(self, call_id: str, staff_name: str) -> None:
        try:
            with self.engine.begin() as db:
                db.execute(insert(claims_t).values(call_id=call_id, staff_name=staff_name, at=datetime.now(UTC)))
        except IntegrityError:
            raise AlreadyClaimed(self.claims()[call_id]["staff_name"]) from None

    def claims(self) -> dict[str, dict[str, Any]]:
        with self.engine.connect() as db:
            return {r.call_id: {"staff_name": r.staff_name, "at": _utc(r.at)} for r in db.execute(select(claims_t))}

    # Log who looked
    def audit(self, action: str, patient_ref: str | None, **detail: Any) -> None:
        with self.engine.begin() as db:
            db.execute(insert(audit_t).values(action=action, patient_ref=patient_ref, at=datetime.now(UTC),
                                              detail=json.dumps(detail, default=str)))

    def audit_for(self, patient_ref: str) -> list[dict[str, Any]]:
        with self.engine.connect() as db:
            rows = db.execute(select(audit_t).where(audit_t.c.patient_ref == patient_ref).order_by(audit_t.c.id))
            return [{"action": r.action, "patient_ref": r.patient_ref, "at": _utc(r.at), **json.loads(r.detail)}
                    for r in rows]
