"""Independent opening-stock scenarios, not orders, receipts or outcomes."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel

WAT = timezone(timedelta(hours=1), name="WAT")
Status = Literal["Ready", "Blocked", "Needs information"]
OptionId = Literal["none", "buy4", "transfer"]
Reservation = Literal["offered", "reserved", "received"]


class Option(BaseModel):
    id: OptionId
    supply_status: Status
    session_status: Status
    missing_quantity: int
    reason: str
    session_reason: str
    next_owner: str
    supply_cost: int
    total_cost: int


class CaseSnapshot(BaseModel):
    case_id: str
    session_at: datetime
    eligible: int
    capacity: int
    per_patient: int
    staff: bool | None
    room: bool | None
    budget: int
    session_cost: int
    on_hand: int
    protected: int
    batch_id: str
    batch_expiry: date
    transfer_at: datetime
    purchase_at: datetime
    reservation: Reservation
    options: list[Option]


@dataclass(frozen=True)
class CaseFacts:
    case_id: str
    session_at: datetime
    eligible: int
    capacity: int
    per_patient: int
    staff: bool | None
    room: bool | None
    budget: int
    session_cost: int
    local_hospital: str
    opening_quantity: int
    protected: int
    local_commitments: int
    local_eligible: bool
    local_expiry: date
    batch_id: str
    donor_hospital: str
    batch_expiry: date
    batch_eligible: bool
    donor_free: int  # Usable after all claims except the current case's own claim.
    transfer_at: datetime
    transfer_quantity: int
    transfer_unit_cost: int
    purchase_at: datetime
    purchase_expiry: date
    purchase_quantity: int
    purchase_unit_cost: int
    reservation: Reservation
    received_quantity: int

    @property
    def session_date(self) -> date:
        return self.session_at.astimezone(WAT).date()

    @property
    def local_usable(self) -> int:
        if not self.local_eligible or self.local_expiry < self.session_date:
            return 0
        return self.opening_quantity - self.protected - self.local_commitments

    def transfer_issue(self) -> str | None:
        if self.local_hospital == self.donor_hospital or not self.batch_eligible:
            return "The offered batch is not eligible for this transfer."
        if self.transfer_at > self.session_at:
            return "The offered delivery arrives after the session starts."
        if self.batch_expiry < self.session_date:
            return "The offered batch expires before the session."
        if self.donor_free < self.transfer_quantity:
            return f"Only {packs(self.donor_free)} remain available from {self.batch_id}; the full offer cannot be reserved."
        return None


def packs(quantity: int) -> str:
    return f"{quantity} pack{'s' if quantity != 1 else ''}"


def session_check(
    case: CaseFacts, gap: int, total_cost: int, supply_owner: str
) -> tuple[Status, str, str]:
    blockers = []
    if gap:
        blockers.append(f"{packs(gap)} short of the booked treatments")
    if not case.eligible:
        blockers.append("no eligible treatments booked")
    if case.eligible > case.capacity:
        blockers.append(f"only {case.capacity} slots approved for {case.eligible} bookings")
    if case.staff is False:
        blockers.append("staff unavailable")
    if case.room is False:
        blockers.append("room unavailable")
    if total_cost > case.budget:
        blockers.append(f"total cost exceeds the budget by USD {total_cost - case.budget}")
    coordinator = f"Hospital {case.local_hospital} coordinator"
    if blockers:
        return "Blocked", "Blocked: " + "; ".join(blockers) + ".", supply_owner if gap else coordinator
    unknown = [name for name, value in (("Staff", case.staff), ("Room", case.room)) if value is None]
    if unknown:
        return "Needs information", "Confirm availability: " + ", ".join(unknown).lower() + ".", coordinator
    return "Ready", "Bookings, slots, staff, room, budget and projected supplies cover the session.", supply_owner


def project(case: CaseFacts, option: OptionId) -> Option:
    required = case.eligible * case.per_patient
    usable = case.local_usable
    supply_cost = 0
    coordinator = f"Hospital {case.local_hospital} coordinator"
    if option == "none":
        reason = f"{packs(usable)} usable from opening stock; no delivery."
        owner = coordinator
    elif option == "buy4":
        supply_cost = case.purchase_quantity * case.purchase_unit_cost
        owner = f"Hospital {case.local_hospital} procurement"
        if case.purchase_at > case.session_at:
            reason = "The purchase arrives after the session starts."
        elif case.purchase_expiry < case.session_date:
            reason = "The purchased packs expire before the session."
        else:
            usable += case.purchase_quantity
            reason = f"{packs(case.purchase_quantity)} would arrive before use and remain in date."
    else:
        supply_cost = case.transfer_quantity * case.transfer_unit_cost
        issue = case.transfer_issue()
        owner = f"Hospital {case.donor_hospital} stores" if case.reservation == "offered" else coordinator
        if issue:
            reason = issue
        else:
            usable += case.transfer_quantity
            reason = f"{packs(case.transfer_quantity)} from {case.batch_id} cover the proposed delivery in time."

    gap = max(0, required - usable)
    total = case.session_cost + supply_cost
    status, session_reason, owner = session_check(case, gap, total, owner)
    return Option(
        id=option, supply_status="Blocked" if gap else "Ready", session_status=status,
        missing_quantity=gap, reason=reason, session_reason=session_reason, next_owner=owner,
        supply_cost=supply_cost, total_cost=total,
    )


def snapshot(case: CaseFacts) -> CaseSnapshot:
    return CaseSnapshot(
        case_id=case.case_id, session_at=case.session_at.astimezone(WAT), eligible=case.eligible,
        capacity=case.capacity, per_patient=case.per_patient, staff=case.staff, room=case.room,
        budget=case.budget, session_cost=case.session_cost,
        on_hand=case.opening_quantity + case.received_quantity, protected=case.protected,
        batch_id=case.batch_id, batch_expiry=case.batch_expiry,
        transfer_at=case.transfer_at.astimezone(WAT), purchase_at=case.purchase_at.astimezone(WAT),
        reservation=case.reservation, options=[project(case, opt) for opt in ("none", "buy4", "transfer")],
    )
