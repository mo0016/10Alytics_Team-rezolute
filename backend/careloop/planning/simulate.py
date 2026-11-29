"""Check and simulate supply options for a single session."""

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


def check_option(case, option):
    """Check whether the option supplies every eligible patient by the session."""
    # Check required fields before using any stock quantities or dates.
    on_hand = case["on_hand_lots"]
    option_lots = option["lots"]
    result = {"option_id": option["option_id"]}
    for lots, fields in (
        (on_hand, ("qty", "days_to_expiry")),
        (option_lots, ("qty", "days_to_expiry", "arrival_day")),
    ):
        for lot in lots:
            for field in fields:
                if lot.get(field) is None:
                    return dict(
                        result,
                        status="Needs information",
                        missing_quantity=None,
                        reason=f"{lot['lot_id']} is missing {field}",
                        next_owner="Hospital A pharmacy",
                    )

    # Count unexpired stock that will be present for the session.
    session_day = case["session_day"]
    needed = case["eligible_patients"] * case["packs_per_patient"]
    usable = [
        lot for lot in on_hand + option_lots
        if lot["days_to_expiry"] > session_day
    ]
    available = sum(
        lot["qty"] for lot in usable if lot.get("arrival_day", session_day) <= session_day
    )
    missing = max(0, needed - available)
    if missing == 0:
        return dict(
            result,
            status="Ready",
            missing_quantity=0,
            reason="Enough usable packs by the session",
            next_owner="Hospital A session lead",
        )

    # Route a late, otherwise usable lot to dispatch and other shortages to the buyer.
    for lot in usable:
        if lot.get("arrival_day", session_day) > session_day:
            return dict(
                result,
                status="Blocked",
                missing_quantity=missing,
                reason=f"{lot['lot_id']} arrives on day {lot['arrival_day']}, after the session",
                next_owner="Hospital B dispatch",
            )
    return dict(
        result,
        status="Blocked",
        missing_quantity=missing,
        reason=f"Short by {missing} packs",
        next_owner="Hospital A buyer",
    )


def simulate_options(case, pressure, n=10000, seed=2026):
    """Compare supply options using the same demand and Hospital B draws."""
    # Draw attendance, walk-ins, and Hospital B use once, in that order.
    rng = np.random.default_rng(seed)
    eligible = case["eligible_patients"]
    surplus = case["hospital_b_surplus"]
    attend = rng.binomial(eligible, case["attendance_probability"], size=n)
    walkin = rng.poisson(eligible * pressure * case["walkin_factor"], size=n)
    b_use = rng.poisson(surplus["own_use_rate"], size=n)
    demand = np.minimum(case["session_capacity"], attend + walkin) * case["packs_per_patient"]
    digest = sha256(attend.tobytes() + walkin.tobytes() + b_use.tobytes()).hexdigest()

    # Score every option against the same draws.
    options = []
    for option in case["options"]:
        result = check_option(case, option)
        result["draws_digest"] = digest
        result.update(_simulate_option(case, option, demand, b_use, result))
        options.append(result)
    return {
        "seed": seed,
        "n": n,
        "pressure": float(pressure),
        "mean_demand": float(demand.mean()),
        "draws_digest": digest,
        "options": options,
    }


def _simulate_option(case, option, demand, b_use, check):
    # Leave metrics unknown when quantities, dates, or expiry information are missing.
    if check["status"] == "Needs information":
        return {
            "p_shortage": None,
            "mean_shortage": None,
            "p95_shortage": None,
            "mean_expired_at_A": None,
            "mean_expired_at_B": None,
            "mean_expired_total": None,
            "cost": None,
        }

    # Separate day-zero stock from stock due after the session.
    available = []
    late_expiry = 0
    horizon = case["horizon_days"]
    option_lots = option["lots"]
    for lot in case["on_hand_lots"] + option_lots:
        expiry = lot["days_to_expiry"]
        quantity = lot["qty"]
        if lot.get("arrival_day", 0) > 0:
            if expiry <= horizon:
                late_expiry += quantity
        elif expiry > 0:
            available.append((expiry, quantity))

    # Track unmet demand and the leftovers due to expire in each draw.
    shortages = []
    expired_at_a = []
    for draw in demand:
        shortage, remaining = fefo_consume(available, int(draw))
        shortages.append(shortage)
        expired_at_a.append(late_expiry + sum(qty for expiry, qty in remaining if expiry <= horizon))

    # Hospital B retains no expiring surplus when the option uses one of its lots.
    transferred = any(lot.get("source") == "hospital_b" for lot in option_lots)
    if transferred:
        expired_at_b = np.zeros_like(b_use)
    else:
        expired_at_b = np.maximum(0, case["hospital_b_surplus"]["qty"] - b_use)

    # Summarize the draw outcomes and the cost of the option packs.
    return {
        "p_shortage": float(np.mean(np.asarray(shortages) > 0)),
        "mean_shortage": float(np.mean(shortages)),
        "p95_shortage": float(np.percentile(shortages, 95)),
        "mean_expired_at_A": float(np.mean(expired_at_a)),
        "mean_expired_at_B": float(np.mean(expired_at_b)),
        "mean_expired_total": float(np.mean(np.asarray(expired_at_a) + expired_at_b)),
        "cost": sum(lot["qty"] * lot["unit_cost"] for lot in option_lots),
    }
