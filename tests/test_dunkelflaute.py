"""Checks for the Dunkelflaute event detection (no internet needed)."""
import pandas as pd
import pytest

from wdpt import dunkelflaute


def _daily(winds, forecasts=None, start="2024-12-01"):
    idx = pd.date_range(start, periods=len(winds), freq="1D", name="date")
    d = pd.DataFrame({"wind_index_era5": winds, "month_local": idx.month, "price_eur_mwh": 100.0,
                      "max_price": 150.0, "price_vs_31d_median": 1.0, "wind_gw": 5.0, "residual_load_gw": 50.0,
                      "temp_index_era5": 2.0, "net_import_gw": 3.0, "gas_gw": 10.0}, index=idx)
    d["wind_index_fc"] = forecasts if forecasts is not None else winds
    return d


def test_events_need_two_consecutive_calm_days():
    #        1  2  3  4  5  6  7  8  9
    winds = [3, 3, 3, 9, 4, 9, 2, 2, 9]
    d = _daily(winds)
    events = dunkelflaute.find_events(d, dunkelflaute.flag_days(d))
    assert list(events["days"]) == [3, 2]                     # the single calm day (5th) is not an event
    assert str(events.loc[2, "start"]) == "2024-12-07"


def test_calm_days_outside_winter_are_ignored():
    d = _daily([3, 3, 3], start="2024-07-01")
    assert not dunkelflaute.flag_days(d).any()


def test_forecast_detection_counts():
    d = _daily([3, 3, 9, 9], forecasts=[3, 9, 3, 9])
    r = dunkelflaute.forecast_detection(d)
    assert (r["hits"], r["misses"], r["false_alarms"]) == (1, 1, 1)
    assert r["POD"] == pytest.approx(0.5) and r["FAR"] == pytest.approx(0.5)
