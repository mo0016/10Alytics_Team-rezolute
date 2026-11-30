"""Show one illustrative next-quarter forecast per system and indicator."""

from pathlib import Path
import sys

import pandas as pd

# Load the existing forecast methods from the backend.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from careloop.evidence.forecast import damped_trend, latest_value, mean_last4


def main():
    # Read the cleaned history and the existing pooled backtest results.
    data = pd.read_csv(ROOT / "data/processed/cleaned_region_by_quarter.csv", encoding="utf-8-sig")
    scores = pd.read_csv(ROOT / "reports/forecast_evaluation.csv", encoding="utf-8-sig")
    scores = scores.loc[scores["horizon"] == 1].set_index(["column", "method"])
    methods = {"elective_wait_weeks": damped_trend, "icu_occupancy_pct": mean_last4}
    target = 29

    # Forecast from earlier quarters only, and attach the reported horizon-one scores.
    rows = []
    for system_id, region in data.groupby("system_id"):
        history = region.loc[region["date_id"] < target].sort_values("date_id")
        if history.empty or history["date_id"].iloc[-1] != target - 1:
            raise ValueError(f"Missing the quarter before {target} for system {system_id}")
        for column, method in methods.items():
            values = history[column].to_numpy()
            score = scores.loc[(column, method.__name__)]
            rows.append({
                "system_id": system_id,
                "date_id": target,
                "column": column,
                "method": method.__name__,
                "forecast": method(values, 1),
                "latest_value": latest_value(values, 1),
                "backtest_mae": score["MAE"],
                "backtest_skill_pct": score["skill_vs_latest_pct"],
                "note": "no forecasting skill claimed",
            })

    # Save the two forecast rows per system.
    pd.DataFrame(rows).to_csv(ROOT / "reports/sample_forecast.csv", index=False)


if __name__ == "__main__":
    main()
