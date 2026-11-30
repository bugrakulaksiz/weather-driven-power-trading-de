"""Data quality checks for the hourly master table. Each check returns a small table to print and read."""
import pandas as pd

from . import config

# Plausibility bounds (not market rules): values outside them are almost certainly data errors.
BOUNDS = {
    "price_eur_mwh": (-500, 5000),
    "load_gw": (25, 90),
    "wind_onshore_gw": (0, 70),
    "wind_offshore_gw": (0, 15),
    "solar_gw": (0, 80),
    "wind_index_era5": (0, 35),
    "wind_index_fc": (0, 35),
    "solar_index_era5": (0, 1100),
    "solar_index_fc": (0, 1100),
    "temp_index_era5": (-30, 45),
    "temp_index_fc": (-30, 45),
}

# Series that should change from hour to hour; long runs of one identical value suggest filled-in data.
STUCK_CHECK = ["price_eur_mwh", "load_gw", "wind_onshore_gw", "wind_offshore_gw", "gas_gw", "lignite_gw"]


def time_index(df):
    """Is the UTC index complete, unique and in order?"""
    expected = pd.date_range(df.index.min(), df.index.max(), freq="1h")
    return pd.Series({
        "first_hour_utc": str(df.index.min()),
        "last_hour_utc": str(df.index.max()),
        "hours": len(df),
        "expected_hours": len(expected),
        "duplicate_hours": int(df.index.duplicated().sum()),
        "missing_hours": len(expected.difference(df.index)),
        "sorted": bool(df.index.is_monotonic_increasing),
    })


def local_day_lengths(df):
    """Hours per local calendar day. With daylight saving time there must be one 23-hour day (March)
    and one 25-hour day (October) per year; everything else 24. Storing time in UTC makes this automatic."""
    counts = df.groupby("date_local").size()
    full = counts.iloc[1:-1]                     # first and last day may be cut by the UTC range
    return full.value_counts().sort_index().rename("days")


def missing_by_year(df, columns):
    return df[columns].isna().groupby(df["year_local"]).sum().astype(int)


def out_of_bounds(df, bounds=BOUNDS):
    rows = {}
    for col, (low, high) in bounds.items():
        if col in df:
            s = df[col].dropna()
            rows[col] = {"min": s.min(), "max": s.max(),
                         "below": int((s < low).sum()), "above": int((s > high).sum())}
    table = pd.DataFrame(rows).T
    return table.astype({"below": int, "above": int})


def _run_lengths(series):
    """Lengths of runs of one identical value (a missing hour breaks a run)."""
    s = series.dropna()
    new_run = (s != s.shift()) | (s.index.to_series().diff() != pd.Timedelta("1h"))
    return s.groupby(new_run.cumsum()).size()


def longest_stuck_run(series):
    runs = _run_lengths(series)
    return int(runs.max()) if len(runs) else 0


def stuck_values(df, columns=STUCK_CHECK, min_hours=6):
    rows = {}
    for col in columns:
        if col in df:
            runs = _run_lengths(df[col])
            rows[col] = {"longest_run_h": int(runs.max()), f"runs_of_{min_hours}h_or_more": int((runs >= min_hours).sum())}
    return pd.DataFrame(rows).T


def solar_at_night(df, threshold_gw=1.0):
    """Hours with no sunlight at any solar point (ERA5) but solar generation above the threshold."""
    dark = df["solar_index_era5"] == 0
    bad = df[dark & (df["solar_gw"] > threshold_gw)]
    return pd.Series({"dark_hours": int(dark.sum()), "dark_hours_with_solar_gen": len(bad),
                      "max_solar_gw_when_dark": round(float(df.loc[dark, "solar_gw"].max()), 2)}, dtype=object)


def forecast_error_by_month(df):
    """Monthly bias (forecast minus ERA5) and mean absolute error, to spot sudden changes in the forecast model."""
    month = df.index.tz_convert(config.LOCAL_TZ).strftime("%Y-%m")
    out = {}
    for name in ["wind_index", "wind_index_onshore", "wind_index_offshore", "temp_index"]:
        err = df[f"{name}_fc"] - df[f"{name}_era5"]
        out[f"{name}_bias"] = err.groupby(month).mean()
        out[f"{name}_mae"] = err.abs().groupby(month).mean()
    table = pd.DataFrame(out)
    table.index.name = "month"
    return table.dropna(how="all")
