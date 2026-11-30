"""Checks for the battery optimisation (no internet needed)."""
import numpy as np
import pandas as pd
import pytest

from wdpt import battery

B = battery.Battery(power_mw=1.0, energy_mwh=2.0, round_trip_efficiency=0.81, cost_eur_per_mwh=5.0)


def _state_of_charge(charge, discharge, b=B):
    eta = b.one_way_efficiency
    return np.cumsum(eta * charge - discharge / eta)


def test_plan_respects_the_physical_limits():
    prices = np.random.default_rng(3).normal(80, 50, 24)
    charge, discharge = battery.plan_day(prices, B)
    soc = _state_of_charge(charge, discharge)
    assert (charge <= 1 + 1e-6).all() and (discharge <= 1 + 1e-6).all()
    assert (soc >= -1e-6).all() and (soc <= 2 + 1e-6).all()
    assert abs(soc[-1]) < 1e-6                                     # empty at the end of the day
    assert not ((charge > 1e-6) & (discharge > 1e-6)).any()        # never both in the same hour


def test_buys_low_sells_high_and_ignores_flat_days():
    prices = np.r_[[100.0] * 10, [0.0] * 3, [100.0] * 4, [300.0] * 3, [100.0] * 4]
    charge, discharge = battery.plan_day(prices, B)
    assert charge[10:13].sum() > 1.9 and discharge[17:20].sum() > 1.5
    flat_c, flat_d = battery.plan_day(np.full(24, 50.0), B)
    assert flat_c.sum() == 0 and flat_d.sum() == 0                # no spread: wear cost makes trading a loss


def test_perfect_foresight_is_never_beaten():
    rng = np.random.default_rng(7)
    actual = rng.normal(80, 40, 24 * 5)
    noisy = actual + rng.normal(0, 30, actual.size)
    dates = pd.Index(np.repeat([f"2025-06-0{i}" for i in range(1, 6)], 24))
    best = battery.backtest(actual, actual, dates, B)["profit_eur"]
    other = battery.backtest(noisy, actual, dates, B)["profit_eur"]
    assert (best >= other - 1e-6).all()


def test_fixed_rule_moves_the_energy_it_stores():
    hours = np.arange(24)
    charge, discharge = battery.fixed_clock_schedule(hours, B)
    assert discharge.sum() == pytest.approx(charge.sum() * B.round_trip_efficiency)
    assert abs(_state_of_charge(charge, discharge)[-1]) < 1e-9


def test_cautious_prices_move_towards_the_ends_of_the_range():
    median, low, high = np.array([100.0]), np.array([60.0]), np.array([180.0])
    buy, sell = battery.cautious_prices(median, low, high, 0.0)
    assert buy[0] == 100 and sell[0] == 100
    buy, sell = battery.cautious_prices(median, low, high, 1.0)
    assert buy[0] == 180 and sell[0] == 60                        # assume buying dear and selling cheap


def test_full_caution_never_trades_on_a_spread_the_range_does_not_support():
    median = np.r_[[50.0] * 12, [70.0] * 12]                        # median spread 20 €/MWh ...
    low, high = median - 30, median + 30                             # ... but the range is ±30 €/MWh
    buy, sell = battery.cautious_prices(median, low, high, 1.0)
    charge, discharge = battery.plan_day(buy, B, sell)
    assert charge.sum() == 0 and discharge.sum() == 0


def test_risk_profile_counts_loss_days():
    r = battery.risk_profile(pd.Series([100.0, -20.0, 50.0, 0.0]))
    assert r["loss_making_days_pct"] == 25 and r["worst_day_eur"] == -20
