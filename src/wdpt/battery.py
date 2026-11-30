"""Phase 4: a battery that trades in the day-ahead auction.

Every day D, before the auction closes on D-1, the battery plans when to charge and discharge during the 24 hours of
day D using a price forecast. The plan is then settled at the actual auction prices. Each day starts and ends empty,
so days are independent and nothing is carried over between them.

The plan is the solution of a small optimisation problem (a mixed-integer linear programme) for each day:

    maximise   sum over hours of  price x (discharge - charge)  -  wear cost x discharge
    subject to state of charge(t) = state of charge(t-1) + efficiency_in x charge(t) - discharge(t) / efficiency_out
               0 <= charge, discharge <= power;   0 <= state of charge <= energy;   empty at the start and end
               the battery cannot charge and discharge in the same hour

The battery is small (1 MW), so its own bids are assumed not to move the price.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp

from . import config


@dataclass(frozen=True)
class Battery:
    power_mw: float = config.BATTERY_POWER_MW
    energy_mwh: float = config.BATTERY_ENERGY_MWH
    round_trip_efficiency: float = config.BATTERY_ROUND_TRIP_EFFICIENCY
    cost_eur_per_mwh: float = config.BATTERY_COST_EUR_PER_MWH

    @property
    def one_way_efficiency(self):
        return self.round_trip_efficiency ** 0.5


def plan_day(prices, battery=Battery(), sell_prices=None):
    """Optimal hourly charge and discharge (MW) for one day, given the prices the plan is based on.

    `prices` are the prices assumed for buying (charging). `sell_prices`, if given, are the prices assumed for selling
    (discharging); a cautious trader can plan with a higher buying and a lower selling price than the median forecast.
    """
    p = np.asarray(prices, dtype=float)
    s = p if sell_prices is None else np.asarray(sell_prices, dtype=float)
    n = len(p)
    eta = battery.one_way_efficiency
    # variables: charge[0:n], discharge[n:2n], state of charge[2n:3n], is_charging[3n:4n] (0 or 1)
    c = np.zeros(4 * n)
    c[:n] = p                                    # buying energy costs money (we minimise, so signs are flipped)
    c[n:2 * n] = -s + battery.cost_eur_per_mwh
    lb = np.zeros(4 * n)
    ub = np.r_[np.full(n, battery.power_mw), np.full(n, battery.power_mw), np.full(n, battery.energy_mwh), np.ones(n)]
    ub[3 * n - 1] = 0                            # empty at the end of the day
    rows, lower, upper = [], [], []
    for t in range(n):
        row = np.zeros(4 * n)                    # soc[t] - soc[t-1] - eta*charge[t] + discharge[t]/eta = 0
        row[2 * n + t] = 1
        if t > 0:
            row[2 * n + t - 1] = -1
        row[t] = -eta
        row[n + t] = 1 / eta
        rows.append(row); lower.append(0); upper.append(0)
        row = np.zeros(4 * n)                    # charge[t] <= power * is_charging[t]
        row[t] = 1
        row[3 * n + t] = -battery.power_mw
        rows.append(row); lower.append(-np.inf); upper.append(0)
        row = np.zeros(4 * n)                    # discharge[t] <= power * (1 - is_charging[t])
        row[n + t] = 1
        row[3 * n + t] = battery.power_mw
        rows.append(row); lower.append(-np.inf); upper.append(battery.power_mw)
    integrality = np.r_[np.zeros(3 * n), np.ones(n)]
    res = milp(c, constraints=LinearConstraint(np.array(rows), lower, upper), bounds=Bounds(lb, ub),
               integrality=integrality)
    if not res.success:
        raise RuntimeError(f"battery optimisation failed: {res.message}")
    charge = np.round(res.x[:n], 9)
    discharge = np.round(res.x[n:2 * n], 9)
    return charge, discharge


def backtest(plan_prices, actual_prices, dates, battery=Battery(), sell_plan_prices=None):
    """Plan every day on `plan_prices` (and `sell_plan_prices` if given), settle at `actual_prices`.
    Returns one row per day."""
    rows = {}
    for day, idx in pd.Series(np.arange(len(dates)), index=dates).groupby(level=0):
        pos = idx.to_numpy()
        sell = None if sell_plan_prices is None else sell_plan_prices[pos]
        charge, discharge = plan_day(plan_prices[pos], battery, sell)
        actual = actual_prices[pos]
        revenue = float((actual * (discharge - charge)).sum())
        wear = float(battery.cost_eur_per_mwh * discharge.sum())
        rows[day] = {"profit_eur": revenue - wear, "discharged_mwh": float(discharge.sum()),
                     "charged_mwh": float(charge.sum())}
    out = pd.DataFrame(rows).T
    out.index.name = "date"
    return out


def fixed_clock_schedule(hours, battery=Battery(), charge_hours=(12, 13), discharge_hours=(18, 19)):
    """A rule that needs no forecast: charge at midday (solar), discharge in the evening peak, every day."""
    eta = battery.one_way_efficiency
    stored = min(battery.power_mw * len(charge_hours) * eta, battery.energy_mwh)       # MWh in the battery
    charge = np.where(np.isin(hours, charge_hours), stored / eta / len(charge_hours), 0.0)
    discharge = np.where(np.isin(hours, discharge_hours), stored * eta / len(discharge_hours), 0.0)
    return charge, discharge


def settle(charge, discharge, actual_prices, dates, battery=Battery()):
    """Daily profit of a given schedule at actual prices."""
    frame = pd.DataFrame({"revenue": actual_prices * (discharge - charge), "discharged_mwh": discharge,
                          "charged_mwh": charge}, index=dates).groupby(level=0).sum()
    frame["profit_eur"] = frame["revenue"] - battery.cost_eur_per_mwh * frame["discharged_mwh"]
    frame.index.name = "date"
    return frame[["profit_eur", "discharged_mwh", "charged_mwh"]]


def summarise(daily_by_strategy, battery=Battery(), reference="perfect_foresight"):
    """Profit per strategy for calendar year 2025 and for the latest 12 months, and as a share of perfect foresight."""
    rows = {}
    ref_total = daily_by_strategy[reference]["profit_eur"].sum()
    for name, daily in daily_by_strategy.items():
        d = pd.to_datetime(daily.index)
        last_12 = d > d.max() - pd.DateOffset(months=12)
        rows[name] = {
            "profit_2025_eur": daily.loc[d.year == 2025, "profit_eur"].sum(),
            "profit_last_12_months_eur": daily.loc[last_12, "profit_eur"].sum(),
            "share_of_perfect_pct": 100 * daily["profit_eur"].sum() / ref_total,
            "full_cycles_per_day": daily["discharged_mwh"].mean() / (battery.energy_mwh * battery.one_way_efficiency),
            "loss_making_days_pct": 100 * (daily["profit_eur"] < 0).mean(),
        }
    return pd.DataFrame(rows).T


def cautious_prices(median, low, high, caution):
    """Prices for a cautious plan: assume buying costs more and selling earns less than the median forecast.

    caution = 0: plan with the median (as before); caution = 1: buy at the high end and sell at the low end of the
    80 % range, i.e. only trade when even a bad outcome is still profitable.
    """
    buy = median + caution * (high - median)
    sell = median - caution * (median - low)
    return buy, sell


def risk_profile(daily_profit):
    """Mean daily profit and how bad the bad days are."""
    worst = daily_profit.nsmallest(max(1, int(round(0.05 * len(daily_profit)))))
    return pd.Series({"mean_eur_per_day": daily_profit.mean(),
                      "loss_making_days_pct": 100 * (daily_profit < 0).mean(),
                      "worst_5pct_days_mean_eur": worst.mean(),
                      "worst_day_eur": daily_profit.min()})
