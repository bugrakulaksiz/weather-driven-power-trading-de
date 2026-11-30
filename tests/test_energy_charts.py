"""Small checks that run without internet: python -m pytest"""
from wdpt import energy_charts

JAN_1_2025 = 1735689600  # 2025-01-01 00:00 UTC in unix seconds


def test_quarter_hours_are_averaged_to_one_hour():
    data = {"unix_seconds": [JAN_1_2025 + 900 * i for i in range(4)], "price": [10, 20, 30, 40]}
    hourly = energy_charts.to_hourly(energy_charts.prices_to_frame(data))
    assert len(hourly) == 1
    assert hourly["price_eur_mwh"].iloc[0] == 25


def test_power_series_are_read_by_name():
    data = {"unix_seconds": [JAN_1_2025],
            "production_types": [{"name": "Solar", "data": [1000]}, {"name": "Load", "data": [50000]}]}
    df = energy_charts.power_to_frame(data)
    assert set(df.columns) == {"Solar", "Load"}
    assert df["Load"].iloc[0] == 50000


def test_missing_values_become_nan():
    data = {"unix_seconds": [JAN_1_2025, JAN_1_2025 + 3600], "price": [50.0, None]}
    hourly = energy_charts.to_hourly(energy_charts.prices_to_frame(data))
    assert hourly["price_eur_mwh"].isna().sum() == 1


def test_hourly_price_has_no_floating_point_noise():
    import pandas as pd
    from wdpt import energy_charts
    idx = pd.date_range("2026-03-01 09:00", periods=4, freq="15min", tz="UTC")
    hourly = energy_charts.to_hourly(pd.DataFrame({"price_eur_mwh": [0.87, 0.0, -0.06, -0.81]}, index=idx))
    assert hourly["price_eur_mwh"].round(4).iloc[0] == 0      # exactly zero, so not counted as negative
