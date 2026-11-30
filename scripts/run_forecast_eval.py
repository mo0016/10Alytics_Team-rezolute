"""Run the quarterly forecasting evaluation from the repository dataset."""

from pathlib import Path
import sys

import pandas as pd


# Resolve paths from the repository so the script can run from any directory.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from careloop.evidence.forecast import summarize, walk_forward


def main():
    # Load the identifiers and indicators needed for scoring.
    columns = ("elective_wait_weeks", "icu_occupancy_pct")
    data = pd.read_csv(
        ROOT / "data/processed/cleaned_region_by_quarter.csv",
        encoding="utf-8-sig",
        usecols=["system_id", "date_id", *columns],
    )
    summaries = []
    for column in columns:
        # Score both horizons and compare methods for this indicator.
        results = pd.concat(
            [walk_forward(data, column, h).assign(horizon=h) for h in (1, 4)],
            ignore_index=True,
        )
        summary = summarize(results)
        summary.insert(0, "column", column)
        summaries.append(summary)

    # Display the combined table and save the same rows as CSV.
    report = pd.concat(summaries, ignore_index=True)
    print(report.to_string(index=False))
    output = ROOT / "reports/forecast_evaluation.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(output, index=False)


if __name__ == "__main__":
    main()
