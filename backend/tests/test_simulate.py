import csv
import json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import numpy as np

from careloop.planning.simulate import check_option, fefo_consume, simulate_options


def load_inputs():
    # Read the same case and region pressure as the terminal runner.
    root = Path(__file__).resolve().parents[2]
    case_path = root / "data/demo/thursday_case.json"
    case = json.loads(case_path.read_text(encoding="utf-8"))
    with (root / "data/processed/region_pressure.csv").open(encoding="utf-8-sig", newline="") as source:
        pressure = next(
            float(row["pressure"]) for row in csv.DictReader(source)
            if int(row["system_id"]) == case["region_system_id"]
        )
    return case, pressure


def test_fefo_consume():
    # Consume all of the earlier lot and one pack from the later lot.
    assert fefo_consume([(21, 4), (45, 6)], 5) == (0, [(45, 5)])


def test_check_option_statuses():
    # Check readiness and routing for the four Thursday case options.
    case, _ = load_inputs()
    results = {
        option["option_id"]: check_option(case, option) for option in case["options"]
    }
    assert results["none"]["status"] == "Blocked"
    assert results["none"]["missing_quantity"] == 4
    assert results["buy4"]["status"] == "Ready"
    assert results["transfer_thu"]["status"] == "Ready"
    friday = results["transfer_fri"]
    assert friday["status"] == "Blocked"
    assert "after the session" in friday["reason"]
    assert friday["next_owner"] == "Hospital B dispatch"


def test_missing_option_field():
    # A transfer with no arrival time should name the missing field and its owner.
    case, _ = load_inputs()
    option = next(option for option in case["options"] if option["option_id"] == "transfer_thu")
    lot = option["lots"][0]
    del lot["arrival_day"]
    result = check_option(case, option)
    assert result["status"] == "Needs information"
    assert result["missing_quantity"] is None
    assert lot["lot_id"] in result["reason"]
    assert "arrival_day" in result["reason"]
    assert result["next_owner"] == "Hospital A pharmacy"


def test_later_transfer_increases_shortage_probability():
    # Move the Thursday transfer one day later while holding the draws fixed.
    case, pressure = load_inputs()
    changed = deepcopy(case)
    transfer = next(option for option in changed["options"] if option["option_id"] == "transfer_thu")
    transfer["lots"][0]["arrival_day"] = 1
    original = simulate_options(case, pressure)
    delayed = simulate_options(changed, pressure)
    before = next(option for option in original["options"] if option["option_id"] == "transfer_thu")
    after = next(option for option in delayed["options"] if option["option_id"] == "transfer_thu")
    assert original["draws_digest"] == delayed["draws_digest"]
    assert after["p_shortage"] > before["p_shortage"]


def test_simulation_repeats_and_shares_draws():
    # Check repeatability and independently recreate the required draw sequence.
    case, pressure = load_inputs()
    results = simulate_options(case, pressure, seed=2026)
    assert results == simulate_options(case, pressure, seed=2026)
    rng = np.random.default_rng(results["seed"])
    n = results["n"]
    eligible = case["eligible_patients"]
    attend = rng.binomial(eligible, case["attendance_probability"], size=n)
    walkin = rng.poisson(eligible * pressure * case["walkin_factor"], size=n)
    b_use = rng.poisson(case["hospital_b_surplus"]["own_use_rate"], size=n)
    expected = sha256(attend.tobytes() + walkin.tobytes() + b_use.tobytes()).hexdigest()
    assert results["draws_digest"] == expected
    assert {option["draws_digest"] for option in results["options"]} == {expected}
