import json
from hashlib import sha256
from pathlib import Path

import numpy as np

from careloop.planning.simulate import check_option, fefo_consume, simulate_options


def load_case():
    # Read the published fixture for all case numbers.
    root = Path(__file__).resolve().parents[2]
    return json.loads((root / "data/demo/thursday_case.json").read_text(encoding="utf-8"))


def test_fefo_consume():
    # Consume all earlier packs before opening the later lot.
    assert fefo_consume([("2026-12-10", 4), ("2027-01-31", 6)], 5) == (
        0, [("2027-01-31", 5)],
    )


def test_check_option_statuses():
    # Check the fixed booking gap and handoff for each option.
    case = load_case()
    rows = {option["option_id"]: check_option(case, option) for option in case["options"]}
    assert [(row["supply_status"], row["missing_quantity"]) for row in rows.values()] == [
        ("Blocked", 4), ("Ready", 0), ("Ready", 0), ("Blocked", 4),
    ]
    assert rows["none"]["reason"] == "Short by 4 packs"
    friday = rows["transfer_fri"]
    assert "after the session" in friday["reason"]
    assert friday["next_owner"] == "Hospital B dispatch"


def test_missing_option_field():
    # Flag missing arrival information before making a supply decision.
    case = load_case()
    option = case["options"][2]
    del option["lots"][0]["arrival_datetime"]
    result = check_option(case, option)
    assert result["supply_status"] == "Needs information"
    assert result["missing_quantity"] is None
    assert "arrival_datetime" in result["reason"]


def test_shortage_cost_and_expiry():
    # Compare simulated shortage, incremental costs, and projected expiry.
    report = simulate_options(load_case())
    assert report["expiry_note"] == "projection, not recorded outcome"
    none, buy, thursday, friday = report["options"]
    assert [row["p_shortage"] for row in (none, buy, thursday, friday)] == [1, 0, 0, 1]
    assert [row["flag_risk"] for row in (none, buy, thursday, friday)] == [True, False, False, True]
    assert none["fixed_booking_gap"] == 4
    assert none["mean_unmet_demand"] == friday["mean_unmet_demand"]
    assert buy["projected_expired_at_B"] == friday["projected_expired_at_B"] == 4
    assert thursday["projected_expired_at_A"] == thursday["projected_expired_at_B"] == 0
    assert buy["total_cost_if_session_runs"] == 680 and buy["fits_budget"]
    assert thursday["total_cost_if_session_runs"] == 240 and thursday["fits_budget"]
    assert friday["total_cost_if_session_runs"] is None
    assert friday["supply_cost_incurred"] == 0 and friday["supply_cost_quoted"] == 40


def test_partial_transfer_leaves_stock_at_b():
    # Move one pack and leave the other three in the original batch.
    case = load_case()
    case["options"][2]["lots"][0]["qty"] = 1
    thursday = simulate_options(case)["options"][2]
    assert thursday["projected_expired_at_B"] == 3


def test_simulation_repeats_and_shares_draws():
    # Recreate the shared attendance draw independently and check repeatability.
    case = load_case()
    report = simulate_options(case, seed=2026)
    assert report == simulate_options(case, seed=2026)
    demand = np.random.default_rng(2026).choice([8, 9, 10], p=[0.2, 0.3, 0.5], size=10000)
    expected = sha256(demand.tobytes()).hexdigest()
    assert report["draws_digest"] == expected
    assert {row["draws_digest"] for row in report["options"]} == {expected}
