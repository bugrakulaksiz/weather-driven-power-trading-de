"""Checks for joining the sources and for the quality checks (no internet needed)."""
import numpy as np
import pandas as pd

from wdpt import dataset, quality


def _hours(start, end):
    return pd.date_range(start, end, freq="1h", tz="UTC", name="time_utc")


def test_join_keeps_all_market_hours_and_names_sources():
    idx = _hours("2024-03-01", "2024-03-01 05:00")
    power = pd.DataFrame({"price_eur_mwh": range(6)}, index=idx)
    era5 = pd.DataFrame({"wind_index": 5.0}, index=idx)
    fc = pd.DataFrame({"wind_index": 6.0}, index=idx[2:])        # forecasts start later
    df = dataset.join_sources(power, era5, fc)
    assert len(df) == 6
    assert {"wind_index_era5", "wind_index_fc", "hour_local"} <= set(df.columns)
    assert df["wind_index_fc"].isna().sum() == 2


def test_daylight_saving_days_have_23_and_25_hours():
    idx = _hours("2024-01-01", "2024-12-31 22:00")               # = 2024-01-01 01:00 to 2024-12-31 23:00 Berlin
    df = dataset.add_calendar(pd.DataFrame(index=idx))
    lengths = quality.local_day_lengths(df)
    assert lengths[23] == 1 and lengths[25] == 1


def test_time_index_finds_gaps_and_duplicates():
    idx = _hours("2024-01-01", "2024-01-01 05:00").delete(3)
    idx = idx.append(idx[:1])
    report = quality.time_index(pd.DataFrame(index=idx).sort_index())
    assert report["missing_hours"] == 1
    assert report["duplicate_hours"] == 1


def test_stuck_run_and_bounds():
    idx = _hours("2024-01-01", "2024-01-01 09:00")
    s = pd.Series([1, 2, 7, 7, 7, 7, 7, 7, 7, 3], index=idx, dtype=float)
    assert quality.longest_stuck_run(s) == 7
    df = pd.DataFrame({"load_gw": [50, 20, np.nan]}, index=idx[:3])
    table = quality.out_of_bounds(df)
    assert table.loc["load_gw", "below"] == 1
