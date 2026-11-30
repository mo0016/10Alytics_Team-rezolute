"""Calculate pressure relative to each region's historical baseline."""


def pressure_index(df):
    """Return one row per region with its baseline, current values, and pressure."""
    # Keep one set of identifying fields per region.
    regions = df[["system_id", "system_code", "country_name"]].drop_duplicates("system_id")
    regions = regions.set_index("system_id")

    # Average ICU occupancy and elective waits over the first eight quarters.
    baseline = (
        df.loc[df["date_id"].between(1, 8)]
        .groupby("system_id")
        .agg(baseline_icu=("icu_occupancy_pct", "mean"),
             baseline_wait=("elective_wait_weeks", "mean"))
    )

    # Average ICU occupancy over the last four quarters and use the final wait value.
    current_icu = (
        df.loc[df["date_id"].between(25, 28)]
        .groupby("system_id")["icu_occupancy_pct"]
        .mean()
        .rename("current_icu")
    )
    current_wait = (
        df.loc[df["date_id"] == 28]
        .set_index("system_id")["elective_wait_weeks"]
        .rename("current_wait")
    )

    # Match values by region and floor the average relative change at zero.
    result = regions.join(baseline).join(current_icu).join(current_wait)
    icu_change = result["current_icu"] / result["baseline_icu"] - 1
    wait_change = result["current_wait"] / result["baseline_wait"] - 1
    result["pressure"] = (0.5 * icu_change + 0.5 * wait_change).clip(lower=0)
    return result.sort_index().reset_index()
