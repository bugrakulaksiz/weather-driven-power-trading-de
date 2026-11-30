"""Checks for the weather indices (no internet needed)."""
import pandas as pd

from wdpt import weather


def _fake_point(wind, radiation, temp, hours=3):
    times = [f"2025-06-01T{h:02d}:00" for h in range(hours)]
    return {"hourly": {"time": times, "wind_speed_100m": [wind] * hours,
                       "shortwave_radiation": radiation, "temperature_2m": [temp] * hours}}


def test_radiation_is_shifted_back_one_hour():
    df = weather.point_to_frame(_fake_point(5, [0, 100, 200], 15))
    # the value labelled 01:00 (mean of 00-01) now belongs to the hour starting 00:00
    assert df["shortwave_radiation"].iloc[0] == 100
    assert pd.isna(df["shortwave_radiation"].iloc[-1])


def test_indices_average_the_right_points():
    frames = {}
    for name, (_, _, role) in weather.POINTS.items():
        wind = 10 if role == "wind_offshore" else 6
        frames[name] = weather.point_to_frame(_fake_point(wind, [0, 400, 400], 20 if role == "city" else 5))
    idx = weather.build_indices(frames)
    assert idx["wind_index_offshore"].iloc[0] == 10
    assert idx["wind_index_onshore"].iloc[0] == 6
    assert idx["temp_index"].iloc[0] == 20
    assert idx["solar_index"].iloc[0] == 400


def test_forecast_columns_are_read_with_suffix():
    from wdpt import forecasts
    times = [f"2025-06-01T{h:02d}:00" for h in range(3)]
    data = {"hourly": {"time": times,
                       "wind_speed_100m" + forecasts.SUFFIX: [7, None, 9],
                       "shortwave_radiation" + forecasts.SUFFIX: [0, 50, 100],
                       "temperature_2m" + forecasts.SUFFIX: [12, 13, 14]}}
    df = weather.point_to_frame(data, suffix=forecasts.SUFFIX)
    assert list(df.columns) == weather.VARIABLES
    assert pd.isna(df["wind_speed_100m"].iloc[1])      # missing forecast stays missing
    assert df["shortwave_radiation"].iloc[0] == 50     # same one-hour shift as ERA5


def test_forecast_years_are_split_and_joined_in_order():
    from wdpt import forecasts
    assert forecasts.year_chunks("2024-01-01", "2026-10-31") == [
        ("2024-01-01", "2024-12-31"), ("2025-01-01", "2025-12-31"), ("2026-01-01", "2026-10-31")]
    a = {"hourly": {"time": ["t1", "t2"], "x": [1, 2]}}
    b = {"hourly": {"time": ["t3"], "x": [3]}}
    assert forecasts.merge_chunks([a, b])["hourly"] == {"time": ["t1", "t2", "t3"], "x": [1, 2, 3]}


def test_named_model_columns_are_renamed():
    from unittest import mock
    from wdpt import forecasts
    times = [f"2025-06-01T{h:02d}:00" for h in range(2)]
    raw = {"hourly": {"time": times, **{v + forecasts.SUFFIX + "_ecmwf_ifs025": [1, 2] for v in weather.VARIABLES}}}
    with mock.patch.object(forecasts, "download_point", return_value=raw):
        idx = forecasts.build_forecast_hourly("ecmwf_ifs025")
    assert idx["temp_index"].iloc[0] == 1
