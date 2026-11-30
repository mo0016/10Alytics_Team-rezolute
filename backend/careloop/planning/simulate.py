"""Check and simulate supply options for a single session."""

from collections import Counter
from datetime import date, datetime
from hashlib import sha256

import numpy as np


def fefo_consume(lots, demand):
    """Consume earliest-expiring stock first and return unmet demand and leftovers."""
    # Work on a sorted copy so the caller can reuse the original lots.
    remaining = []
    for expiry, quantity in sorted(lots, key=lambda lot: lot[0]):
        used = min(quantity, demand)
        demand -= used
        if quantity > used:
            remaining.append((expiry, quantity - used))
    return demand, remaining


def _stock(case, option):
    # Opening inventory is already present; offered stock needs an arrival time.
    session = datetime.fromisoformat(case["session_datetime"])
    opening = case["on_hand_lots"]
    offers = option["lots"]
    for lots, fields in (
        (opening, ("location", "qty", "expiry_date")),
        (offers, ("location", "qty", "expiry_date", "arrival_datetime", "unit_cost")),
    ):
        for lot in lots:
            for field in fields:
                if lot.get(field) is None:
                    raise ValueError(f"{lot['lot_id']} is missing {field}")

    # Only transfers within the available donor quantity and original expiry can proceed.
    donors = {lot["lot_id"]: lot for lot in opening if lot["location"] == "B"}
    offered = Counter()
    for lot in offers:
        if lot.get("source_location") == "B":
            batch = lot.get("batch_id")
            donor = donors.get(batch)
            offered[batch] += lot["qty"]
            if (donor is None or donor["expiry_date"] != lot["expiry_date"]
                    or offered[batch] > donor["qty"] - donor.get("protected_qty", 0)):
                raise ValueError(f"{lot['lot_id']} needs a valid unprotected donor batch")

    # Separate received stock from offers arriving after the session.
    received, late = [], []
    for lot in offers:
        if lot["location"] == "A" and date.fromisoformat(lot["expiry_date"]) > session.date():
            arrival = datetime.fromisoformat(lot["arrival_datetime"])
            (received if arrival <= session else late).append(lot)
    return session, received, late


def _usable_at_a(case, session, received):
    # Keep A's emergency reserve separate from stock for the session.
    return [
        (date.fromisoformat(lot["expiry_date"]), lot["qty"] - lot.get("protected_qty", 0))
        for lot in case["on_hand_lots"] + received
        if lot["location"] == "A" and date.fromisoformat(lot["expiry_date"]) > session.date()
    ]


def check_option(case, option):
    """Check whether the option covers every booking by the session."""
    # Explain missing inputs before counting stock.
    result = {"option_id": option["option_id"]}
    try:
        session, received, late = _stock(case, option)
    except (ValueError, TypeError) as error:
        return dict(result, supply_status="Needs information", missing_quantity=None,
                    reason=str(error), next_owner="Hospital A pharmacy")

    # Check the fixed booking gap and give the team its next action.
    missing = max(0, case["booked"] - sum(qty for _, qty in _usable_at_a(case, session, received)))
    if missing == 0:
        status, reason, owner = "Ready", "Enough usable packs by the session", "Hospital A session lead"
    elif late:
        lot = late[0]
        status = "Blocked"
        reason = f"{lot['lot_id']} arrives {lot['arrival_datetime']}, after the session"
        owner = "Hospital B dispatch"
    else:
        status, reason, owner = "Blocked", f"Short by {missing} packs", "Hospital A buyer"
    return dict(result, supply_status=status, missing_quantity=missing, reason=reason, next_owner=owner)


def simulate_options(case, n=10000, seed=2026):
    """Compare independent offers with one shared attendance sample."""
    # Draw booked attendance once, without walk-ins or regional pressure.
    rng = np.random.default_rng(seed)
    attendance = case["attendance"]
    demand = rng.choice([int(key) for key in attendance], p=list(attendance.values()), size=n)
    digest = sha256(demand.tobytes()).hexdigest()

    # Keep each option's booking gap separate from its simulated shortage.
    rows = []
    for option in case["options"]:
        row = check_option(case, option)
        row.update(_simulate_option(case, option, demand, row))
        row["draws_digest"] = digest
        rows.append(row)
    return {"case_id": case["case_id"], "seed": seed, "n": n,
            "mean_demand": float(demand.mean()), "draws_digest": digest,
            "expiry_note": "projection, not recorded outcome", "options": rows}


def _simulate_option(case, option, demand, check):
    # Start with unknown metrics when the supply information is incomplete.
    metrics = dict.fromkeys(("p_shortage", "flag_risk", "mean_unmet_demand",
                            "supply_cost_incurred", "supply_cost_quoted",
                            "total_cost_if_session_runs", "fits_budget",
                            "projected_expired_at_A", "projected_expired_at_B"))
    metrics["fixed_booking_gap"] = check["missing_quantity"]
    if check["supply_status"] == "Needs information":
        return metrics

    # Model session demand with earliest-expiring packs first.
    session, received, _ = _stock(case, option)
    usable = _usable_at_a(case, session, received)
    through = date.fromisoformat(case["track_through"])
    outcomes = [fefo_consume(usable, int(draw)) for draw in demand]
    shortages = np.array([unmet for unmet, _ in outcomes])
    # Include opening packs left untouched because they already expired or were protected.
    untouched_a = 0
    for lot in case["on_hand_lots"]:
        expiry = date.fromisoformat(lot["expiry_date"])
        if lot["location"] == "A" and expiry <= through:
            untouched_a += lot["qty"] if expiry <= session.date() else lot.get("protected_qty", 0)
    expired_a = [
        untouched_a + sum(qty for expiry, qty in left if expiry <= through)
        for _, left in outcomes
    ]

    # Subtract only the on-time transfer quantities from B's eligible inventory.
    transferred = Counter()
    for lot in received:
        if lot.get("source_location") == "B":
            transferred[lot["batch_id"]] += lot["qty"]
    expired_b = sum(
        lot["qty"] - transferred[lot["lot_id"]]
        for lot in case["on_hand_lots"]
        if lot["location"] == "B" and date.fromisoformat(lot["expiry_date"]) <= through
    )

    # Only received supply incurs cost; only ready sessions have a total and a budget check.
    incurred = sum(lot["qty"] * lot["unit_cost"] for lot in received)
    quoted = sum(lot["qty"] * lot["unit_cost"] for lot in option["lots"])
    total = incurred + case["extra_session_cost"] if check["supply_status"] == "Ready" else None
    risk = float(np.mean(shortages > 0))
    return dict(metrics, p_shortage=risk, flag_risk=risk > case["shortage_risk_threshold"],
                mean_unmet_demand=float(shortages.mean()), supply_cost_incurred=incurred,
                supply_cost_quoted=quoted, total_cost_if_session_runs=total,
                fits_budget=None if total is None else total <= case["budget"],
                projected_expired_at_A=float(np.mean(expired_a)), projected_expired_at_B=expired_b)
