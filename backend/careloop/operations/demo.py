"""Disposable copies of the fictional case with role-specific demo credentials."""

import os
from dataclasses import replace
from datetime import datetime
from hashlib import sha256
from secrets import token_urlsafe
from typing import Literal
from uuid import uuid4

import psycopg
from pydantic import BaseModel

from . import store
from .rules import CaseFacts, CaseSnapshot, snapshot

CASE_PREFIX = "demo:"
SESSION_LIMIT = 128

Role = Literal["coordinator", "stores"]


class DemoSession(BaseModel):
    case: CaseSnapshot
    expires_at: datetime
    tokens: dict[Role, str]


class DemoCapacityReached(Exception):
    pass


def enabled() -> bool:
    return os.environ.get("CARELOOP_DEMO_ENABLED") == "1"


def case_snapshot(case: CaseFacts) -> CaseSnapshot:
    return snapshot(replace(case, case_id=store.SAMPLE_CASE, batch_id=store.SAMPLE_DONOR_BATCH))


def _token_hash(token: str) -> str:
    return sha256(token.encode("ascii")).hexdigest()


def authenticate(token: str) -> tuple[str, Role] | None:
    if not enabled() or len(token) != 43 or not token.isascii():
        return None
    digest = _token_hash(token)
    with store.connection() as conn:
        row = conn.execute("""SELECT case_id, coordinator_token_hash = %s AS is_coordinator
                             FROM careloop_demo_sessions
                             WHERE (coordinator_token_hash = %s OR stores_token_hash = %s)
                               AND expires_at > statement_timestamp()""",
                           (digest, digest, digest)).fetchone()
    if row is None:
        return None
    return row["case_id"], "coordinator" if row["is_coordinator"] else "stores"


def _prune_expired(conn: psycopg.Connection) -> None:
    expired = conn.execute("""SELECT c.case_id, c.local_batch_id, c.batch_id
                             FROM careloop_demo_sessions d JOIN careloop_cases c USING (case_id)
                             WHERE d.expires_at <= statement_timestamp()
                             FOR UPDATE OF c""").fetchall()
    if not expired:
        return
    cases = [row["case_id"] for row in expired]
    batches = [row[key] for row in expired for key in ("local_batch_id", "batch_id")]
    conn.execute("DELETE FROM careloop_transfers WHERE case_id = ANY(%s)", (cases,))
    # Deleting the case also removes the session and both token hashes.
    conn.execute("DELETE FROM careloop_cases WHERE case_id = ANY(%s)", (cases,))
    conn.execute("DELETE FROM careloop_batches WHERE batch_id = ANY(%s)", (batches,))


def create_session() -> DemoSession:
    case_id = CASE_PREFIX + uuid4().hex
    coordinator, stores = token_urlsafe(32), token_urlsafe(32)
    with store.connection() as conn:
        # Serialize allocation and expiry cleanup so the public route stays bounded.
        conn.execute("SELECT pg_advisory_xact_lock(736381043)")
        _prune_expired(conn)
        if conn.execute("SELECT count(*) AS total FROM careloop_demo_sessions").fetchone()["total"] >= SESSION_LIMIT:
            raise DemoCapacityReached
        store.seed_sample_case(conn, case_id)
        row = conn.execute("""INSERT INTO careloop_demo_sessions
                             (case_id, coordinator_token_hash, stores_token_hash, expires_at)
                             VALUES (%s, %s, %s, statement_timestamp() + interval '2 hours')
                             RETURNING expires_at""",
                           (case_id, _token_hash(coordinator), _token_hash(stores))).fetchone()
        case = store.read_case(conn, case_id)
    return DemoSession(case=case_snapshot(case), expires_at=row["expires_at"],
                       tokens={"coordinator": coordinator, "stores": stores})
