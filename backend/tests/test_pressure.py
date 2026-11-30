from pathlib import Path

import pandas as pd
import pytest

from careloop.evidence.pressure import pressure_index


@pytest.fixture(scope="module")
def pressure():
    # Calculate pressure using the same source file as the script.
    root = Path(__file__).resolve().parents[2]
    path = root / "data" / "processed" / "cleaned_region_by_quarter.csv"
    return pressure_index(pd.read_csv(path, encoding="utf-8-sig"))


def test_pressure_has_one_row_per_region(pressure):
    # All 212 regions should appear exactly once.
    assert len(pressure) == 212
    assert pressure["system_id"].is_unique


def test_pressure_values_are_complete_and_nonnegative(pressure):
    # Every result should be present and every pressure score at least zero.
    assert pressure.notna().all().all()
    assert (pressure["pressure"] >= 0).all()


def test_pressure_for_system_one(pressure):
    # Verify the pressure score for the first region against the expected value.
    score = pressure.set_index("system_id").loc[1, "pressure"]
    assert score == pytest.approx(0.4637, abs=0.001)
