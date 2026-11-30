"""Forecast quarterly indicators and evaluate them on held-out quarters."""

import numpy as np
import pandas as pd


def latest_value(history, h):
    # Repeat the most recent observation.
    return float(history[-1])


def mean_last4(history, h):
    # Average up to four recent observations.
    return float(np.mean(history[-4:]))


def damped_trend(history, h, damp=0.5, window=8):
    # Fit a line to the observations in the trailing window.
    t = np.arange(len(history))[-window:]
    slope, intercept = np.polyfit(t, history[-window:], 1)
    # Extend the fitted line from the final known quarter with a damped slope.
    return float(slope * (len(history) - 1) + intercept + slope * damp * h)


def walk_forward(df, column, horizon, first_origin=20):
    """Score each forecast using only values through its origin quarter."""
    methods = (latest_value, mean_last4, damped_trend)
    records = []
    for system_id, region in df.groupby("system_id"):
        # Sort observations by quarter within each region.
        values = region.set_index("date_id")[column].sort_index()
        for origin in range(first_origin, 28 - horizon + 1):
            # Keep the target out of the training history.
            target_date_id = origin + horizon
            history = values.loc[:origin].to_numpy()
            actual = values.loc[target_date_id]
            # Compare each prediction with the held-out observation.
            for method in methods:
                prediction = method(history, horizon)
                records.append(
                    (system_id, origin, target_date_id, method.__name__, abs(actual - prediction))
                )
    return pd.DataFrame.from_records(
        records, columns=["system_id", "origin", "target_date_id", "method", "abs_error"]
    )


def summarize(results):
    """Report sample size, MAE, and percentage improvement over latest value."""
    # Aggregate errors separately for each horizon and method.
    summary = results.groupby(["horizon", "method"], as_index=False).agg(
        n=("abs_error", "size"), MAE=("abs_error", "mean")
    )
    # Compare with the matching horizon's baseline. Skill is undefined at zero baseline MAE.
    baseline = summary.loc[summary["method"] == "latest_value"].set_index("horizon")["MAE"]
    baseline_mae = summary["horizon"].map(baseline)
    summary["skill_vs_latest_pct"] = 100 * (
        1 - summary["MAE"] / baseline_mae.where(baseline_mae != 0)
    )
    return summary
