"""The price forecast must never use information from the delivery day or later (no internet needed)."""
import numpy as np
import pandas as pd

from wdpt import dataset, features, price_model


def _hourly(days=60, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2025-01-01", periods=24 * days, freq="1h", tz="UTC", name="time_utc")
    df = dataset.add_calendar(pd.DataFrame(index=idx))
    n = len(df)
    df["price_eur_mwh"] = 80 + 20 * np.sin(np.arange(n) / 24 * 2 * np.pi) + rng.normal(0, 10, n)
    df["residual_load_gw"] = rng.uniform(10, 60, n)
    df["load_gw"] = rng.uniform(40, 70, n)
    for col in features.WEATHER_COLUMNS:
        df[f"{col}_fc"] = rng.uniform(0, 10, n)
        df[f"{col}_era5"] = rng.uniform(0, 10, n)
    return df


def test_features_do_not_see_the_delivery_day_prices():
    df = _hourly()
    day = "2025-02-10"
    before = features.build_features(df)
    changed = df.copy()
    future = changed["date_local"] >= day
    changed.loc[future, ["price_eur_mwh", "residual_load_gw", "load_gw"]] += 1000   # change day D and later
    after = features.build_features(changed)
    rows = df["date_local"] == day
    pd.testing.assert_frame_equal(before[rows], after[rows])


def test_walk_forward_does_not_train_on_the_test_month_or_later():
    df = _hourly(days=90)
    f = features.build_features(df).iloc[24 * 8:]
    y = df["price_eur_mwh"].iloc[24 * 8:]
    months = pd.Series(f.index.tz_convert("Europe/Berlin").strftime("%Y-%m"), index=f.index)
    first = price_model.walk_forward(f, y, months, ["2025-02"])
    y_changed = y.copy()
    y_changed[months >= "2025-02"] += 500                      # the test month's prices (the target) change
    second = price_model.walk_forward(f, y_changed, months, ["2025-02"])
    pd.testing.assert_series_equal(first, second)


def test_naive_weekly_mix_uses_last_week_on_mondays():
    f = pd.DataFrame({"weekday": [0, 2], "price_same_hour_d1": [10.0, 10.0], "price_same_hour_d7": [70.0, 70.0]})
    naive = price_model.naive_forecasts(f)
    assert list(naive["naive_weekly_mix"]) == [70.0, 10.0]


def test_errors_by_regime_sign_of_bias():
    idx = pd.date_range("2025-01-01", periods=100, freq="1h", tz="UTC")
    actual = pd.Series(np.r_[[-10.0] * 10, [50.0] * 85, [500.0] * 5], index=idx)
    forecast = pd.Series(np.r_[[5.0] * 10, [50.0] * 85, [200.0] * 5], index=idx)   # too high when negative, too low at spikes
    table = price_model.errors_by_regime(forecast, actual * 0 + 50, actual)
    assert table.loc["negative price", "model_bias"] == 15
    assert table.loc["top 5% prices", "model_bias"] == -300
    assert table.loc["other hours", "model_MAE"] == 0


def test_calibration_uses_only_earlier_months_and_widens_too_narrow_ranges():
    idx = pd.date_range("2025-01-01", periods=24 * 120, freq="1h", tz="UTC")
    months = pd.Series(idx.tz_convert("Europe/Berlin").strftime("%Y-%m"), index=idx)
    rng = np.random.default_rng(1)
    actual = pd.Series(rng.normal(100, 20, len(idx)), index=idx)
    lower = pd.Series(95.0, index=idx)          # far too narrow
    upper = pd.Series(105.0, index=idx)
    lo, hi = price_model.calibrate_interval(lower, upper, actual, months, window=2, alpha=0.2)
    assert lo[months < "2025-03"].isna().all()                    # no history yet
    later = months >= "2025-03"
    q = price_model.interval_quality(lo[later], hi[later], actual[later], alpha=0.2)
    assert 75 < q["coverage_pct"] < 85
    # changing actual prices in the month being forecast must not change that month's range
    changed = actual.copy()
    changed[months == "2025-04"] += 1000
    lo2, _ = price_model.calibrate_interval(lower, upper, changed, months, window=2, alpha=0.2)
    pd.testing.assert_series_equal(lo[months == "2025-04"], lo2[months == "2025-04"])


def test_interval_score_penalises_misses():
    actual = pd.Series([10.0, 50.0])
    q = price_model.interval_quality(pd.Series([0.0, 0.0]), pd.Series([20.0, 20.0]), actual, alpha=0.2)
    assert q["coverage_pct"] == 50
    assert q["interval_score"] == 20 + 0.5 * (2 / 0.2) * 30       # width + penalty for the 30 € miss, averaged
