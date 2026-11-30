"""Checks for the merit-order analysis (no internet needed)."""
import numpy as np
import pandas as pd
import pytest

from wdpt import dataset, market


def _two_years(seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2024-01-01", "2025-12-31 23:00", freq="1h", tz="UTC", name="time_utc")
    df = dataset.add_calendar(pd.DataFrame(index=idx))
    shift = np.where(df["year_local"] == 2025, -5.0, 0.0)           # less residual load in 2025
    df["residual_load_gw"] = rng.uniform(10, 50, len(df)) + shift
    cost = np.where(df["year_local"] == 2025, 3.0, 2.0)             # each GW more expensive in 2025
    df["price_eur_mwh"] = cost * df["residual_load_gw"] + rng.normal(0, 5, len(df))
    return df


def test_decomposition_adds_up_and_has_the_right_signs():
    r = market.decompose_price_change(_two_years(), 2024, 2025)
    assert r["curve_shift"] + r["load_mix"] == pytest.approx(r["change"], abs=0.5)
    assert r["curve_shift"] > 0          # the curve got steeper
    assert r["load_mix"] < 0             # lower residual load pulled the price down


def test_merit_order_curve_rises_with_residual_load():
    curves = market.merit_order_curves(_two_years())
    c = curves[2024].dropna()
    assert c.is_monotonic_increasing
    assert curves[2025].dropna().iloc[-1] > c.iloc[-1]


def test_implied_cost_only_uses_hours_in_the_band():
    df = _two_years()
    s = market.implied_gas_cost(df, band=(35, 45))
    assert s.loc["2024-06"] == pytest.approx(2.0 * 40, abs=3)


def _one_day():
    idx = pd.date_range("2025-06-01 22:00", periods=24, freq="1h", tz="UTC", name="time_utc")   # local 00-23
    df = dataset.add_calendar(pd.DataFrame(index=idx))
    df["solar_gw"] = [0.0] * 8 + [10.0] * 8 + [0.0] * 8          # sun from 08 to 16 local
    df["wind_gw"] = 5.0
    df["price_eur_mwh"] = [100.0] * 8 + [-10.0] * 8 + [100.0] * 8  # negative while the sun shines
    return df


def test_capture_price_weights_by_generation():
    c = market.capture_prices(_one_day()).iloc[0]
    assert c["solar_capture_price"] == pytest.approx(-10)
    assert c["wind_capture_price"] == pytest.approx(c["baseload_price"])
    assert c["solar_pct_output_at_negative_price"] == pytest.approx(100)


def test_negative_price_summary_counts_runs_and_timing():
    s = market.negative_price_summary(_one_day()).iloc[0]
    assert s["negative_hours"] == 8 and s["longest_run_h"] == 8
    assert s["pct_between_10_and_17h"] == pytest.approx(75)       # 10-15 of 08-15
