from pathlib import Path

import numpy as np
import pandas as pd
import pytest


from careloop.evidence import forecast


@pytest.fixture
def data():
    # Read the same quarterly data used by the evaluation script.
    root = Path(__file__).resolve().parents[2]
    return pd.read_csv(
        root / "data/processed/cleaned_region_by_quarter.csv", encoding="utf-8-sig"
    )


def test_latest_value():
    # The forecast should repeat the last known value.
    assert forecast.latest_value(np.array([1, 2, 3]), 1) == 3


@pytest.mark.parametrize(("damp", "expected"), [(1, 12), (0.5, 11)])
def test_damped_trend(damp, expected):
    # Compare the fitted forecasts with the expected values for a linear series.
    history = np.arange(1, 11)
    assert forecast.damped_trend(history, 2, damp=damp) == pytest.approx(expected)


def test_walk_forward_uses_only_known_quarters(monkeypatch, data):
    # Track the inputs and predictions for the final two four-quarter origins.
    column = "elective_wait_weeks"
    region = data.loc[data["system_id"] == data["system_id"].iloc[0]].sort_values("date_id")
    predictions = []

    def record_prediction(method):
        def predict(history, h):
            origin = 23 + len(predictions) // 3
            expected = region.loc[region["date_id"] <= origin, column].to_numpy()
            np.testing.assert_array_equal(history, expected)
            prediction = method(history, h)
            predictions.append(prediction)
            return prediction

        predict.__name__ = method.__name__
        return predict

    # Capture all three methods while preserving their behavior.
    for method in ("latest_value", "mean_last4", "damped_trend"):
        monkeypatch.setattr(forecast, method, record_prediction(getattr(forecast, method)))

    # Change the target quarters and compare the predictions themselves.
    forecast.walk_forward(region, column, 4, first_origin=23)
    original = predictions.copy()
    predictions.clear()
    changed = region.copy()
    future = changed["date_id"] >= 27
    changed.loc[future, column] = changed.loc[future, column].max()
    assert not changed[column].equals(region[column])
    forecast.walk_forward(changed, column, 4, first_origin=23)
    assert len(original) == 6
    assert predictions == original


@pytest.mark.parametrize(("horizon", "expected"), [(1, 1696), (4, 1060)])
def test_rows_per_method(horizon, expected, data):
    # Each method should score every region at every eligible origin.
    results = forecast.walk_forward(data, "elective_wait_weeks", horizon)
    assert results.groupby("method").size().to_dict() == {
        "latest_value": expected,
        "mean_last4": expected,
        "damped_trend": expected,
    }
