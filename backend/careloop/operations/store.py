"""PostgreSQL unit of work. Callers commit the action and its snapshot together."""

import os
from pathlib import Path

import psycopg
from psycopg import IsolationLevel, sql
from psycopg.rows import dict_row

from .rules import CaseFacts, project


SAMPLE_CASE = "THU-001"
SAMPLE_DONOR_BATCH = "B-DEC10"


class CaseNotFound(Exception):
    pass


class Conflict(Exception):
    pass


def connection() -> psycopg.Connection:
    conn = psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)
    # A transaction waiting for the batch lock must see the previous owner's
    # committed claim in its subsequent read, even on a stricter server default.
    conn.isolation_level = IsolationLevel.READ_COMMITTED
    return conn


def initialize() -> None:
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with connection() as conn:
        # Serialize first boot across workers. All DDL and seed data commit once.
        conn.execute("SELECT pg_advisory_xact_lock(736381042)")
        conn.execute(schema)
        seed_sample_case(conn, SAMPLE_CASE)


def seed_sample_case(conn: psycopg.Connection, case_id: str) -> None:
    prefix = "" if case_id == SAMPLE_CASE else case_id + "/"
    local_batch = prefix + "A-JAN31"
    donor_batch = prefix + SAMPLE_DONOR_BATCH
    # B's separately protected stock is not part of the offered lot.
    conn.execute("""INSERT INTO careloop_batches (batch_id, hospital, expires_on,
                 opening_quantity, protected, local_commitments, eligible)
                 VALUES (%s, 'A', '2027-01-31', 8, 2, 0, true),
                        (%s, 'B', '2026-12-10', 4, 0, 0, true)
                 ON CONFLICT (batch_id) DO NOTHING""", (local_batch, donor_batch))
    conn.execute("""INSERT INTO careloop_cases
                 (case_id, local_batch_id, batch_id, session_at, eligible, capacity, per_patient,
                  staff, room, budget, session_cost, purchase_at, purchase_expiry, purchase_quantity,
                  purchase_unit_cost, transfer_at, transfer_quantity, transfer_unit_cost)
                 VALUES (%s, %s, %s, '2026-12-03T09:00:00+01:00', 10, 10, 1, true, true,
                         700, 200, '2026-12-02T16:00:00+01:00', '2027-01-31', 4, 120,
                         '2026-12-03T08:00:00+01:00', 4, 10)
                 ON CONFLICT (case_id) DO NOTHING""", (case_id, local_batch, donor_batch))


_CASE = """
SELECT c.case_id, c.session_at, c.eligible, c.capacity, c.per_patient, c.staff, c.room,
       c.budget, c.session_cost, a.hospital AS local_hospital, a.opening_quantity,
       a.protected, a.local_commitments, a.eligible AS local_eligible, a.expires_on AS local_expiry,
       b.batch_id, b.hospital AS donor_hospital, b.expires_on AS batch_expiry, b.eligible AS batch_eligible,
       b.opening_quantity - b.protected - b.local_commitments - COALESCE((
           SELECT SUM(other.quantity) FROM careloop_transfers other
           WHERE other.batch_id = b.batch_id AND other.case_id <> c.case_id
       ), 0) AS donor_free,
       c.transfer_at, c.transfer_quantity, c.transfer_unit_cost, c.purchase_at, c.purchase_expiry,
       c.purchase_quantity, c.purchase_unit_cost,
       CASE WHEN own.received_at IS NOT NULL THEN 'received'
            WHEN own.case_id IS NOT NULL THEN 'reserved' ELSE 'offered' END AS reservation,
       CASE WHEN own.received_at IS NOT NULL THEN own.quantity ELSE 0 END AS received_quantity
FROM careloop_cases c
JOIN careloop_batches a ON a.batch_id = c.local_batch_id
JOIN careloop_batches b ON b.batch_id = c.batch_id
LEFT JOIN careloop_transfers own ON own.case_id = c.case_id
WHERE c.case_id = %s
"""


def read_case(conn: psycopg.Connection, case_id: str, *, lock: bool = False) -> CaseFacts:
    if lock:
        # Lock the shared donor lot, not just this case's offer. This statement
        # precedes the availability read so a competing committed claim is visible.
        row = conn.execute(
            """SELECT c.case_id FROM careloop_cases c
               JOIN careloop_batches b ON b.batch_id = c.batch_id
               WHERE c.case_id = %s FOR UPDATE OF c, b""", (case_id,)
        ).fetchone()
        if row is None:
            raise CaseNotFound
    row = conn.execute(_CASE, (case_id,)).fetchone()
    if row is None:
        raise CaseNotFound
    return CaseFacts(**row)


def edit_case(conn: psycopg.Connection, case: CaseFacts, changes: dict) -> CaseFacts:
    if not changes or changes.keys() - {"staff", "room", "transfer_at"}:
        raise ValueError("Expected staff, room or transfer_at.")
    if (case.reservation != "offered" and "transfer_at" in changes
            and changes["transfer_at"] != case.transfer_at):
        raise Conflict("The approved transfer time is fixed. Staff and room confirmations can still change.")
    fields = sql.SQL(", ").join(sql.SQL("{} = %s").format(sql.Identifier(field)) for field in changes)
    conn.execute(sql.SQL("UPDATE careloop_cases SET {} WHERE case_id = %s").format(fields),
                 (*changes.values(), case.case_id))
    return read_case(conn, case.case_id)


def reserve(conn: psycopg.Connection, case: CaseFacts) -> CaseFacts:
    if case.reservation != "offered":
        raise Conflict("This offer has already been reserved or received.")
    issue = case.transfer_issue()
    if issue:
        raise Conflict(issue)
    option = project(case, "transfer")
    if option.missing_quantity:
        raise Conflict("The offered quantity does not cover the booking gap.")
    if option.supply_cost > case.budget:
        raise Conflict("The transfer quote exceeds the available budget.")
    conn.execute("INSERT INTO careloop_transfers (case_id, batch_id, quantity) VALUES (%s, %s, %s)",
                 (case.case_id, case.batch_id, case.transfer_quantity))
    return read_case(conn, case.case_id)


def receive(conn: psycopg.Connection, case: CaseFacts) -> CaseFacts:
    if case.reservation == "received":
        return case
    if case.reservation == "offered":
        raise Conflict("The stores lead must reserve this offer before receipt can be recorded.")
    conn.execute("UPDATE careloop_transfers SET received_at = statement_timestamp() WHERE case_id = %s",
                 (case.case_id,))
    return read_case(conn, case.case_id)
