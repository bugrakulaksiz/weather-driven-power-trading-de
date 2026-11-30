"""Phase 4, step 2: (a) can the forecast ranges make the battery safer? (b) how much do the results depend on the
battery assumptions?

(a) Cautious planning: plan as if buying costs more and selling earns less than the median forecast, moving towards
    the ends of the 80 % range. caution = 0 is the median forecast, caution = 1 only trades if even the bad end of the
    range is profitable.
(b) Sensitivity: change one assumption at a time (storage duration, efficiency, wear cost) and compare perfect
    foresight, the model forecast and yesterday's prices.

Run from the project folder:  python scripts/12_battery_risk_and_sensitivity.py   (needs steps 8 and 10; ~3 minutes)
"""
from dataclasses import replace

import pandas as pd

from wdpt import battery, config, plotting

pd.set_option("display.width", 220)
CAUTION_LEVELS = [0.0, 0.25, 0.5, 0.75, 1.0]


def last_12_months(daily):
    d = pd.to_datetime(daily.index)
    return daily[d > d.max() - pd.DateOffset(months=12)]


def plot_caution(table, path):
    fig, ax = plotting.new_figure(9, 4.8)
    x = table.index.to_numpy()
    y = table["profit_last_12_months_eur"].to_numpy() / 1000
    ax.plot(x, y, color=plotting.BLUE, linewidth=2.2, marker="o", markersize=6)
    for xi, yi, loss, mwh in zip(x, y, table["loss_making_days_pct"], table["discharged_mwh_per_day"]):
        ax.annotate(f"{yi:.1f} k€\n{loss:.1f} % loss days\n{mwh:.2f} MWh/day sold", (xi, yi), xytext=(0, -42),
                    textcoords="offset points", ha="center", fontsize=7.5, color=plotting.TEXT)
    ax.set_xticks(x, [f"{v:g}" for v in x])
    ax.set_ylim(y.min() * 0.6, y.max() * 1.08)
    plotting.finish(fig, ax, "Caution costs profit but cuts loss days and battery use",
                    "Battery planned with prices moved from the median towards the cautious end of the 80 % range; "
                    "profit Nov 2025 - Oct 2026", "Caution (0 = median forecast, 1 = end of the 80 % range)",
                    "Profit (thousand €)", path)


def plot_sensitivity(table, path):
    fig, ax = plotting.new_figure(9, 4.8)
    labels = table.index.tolist()
    values = table["extra_vs_yesterday_eur"].to_numpy() / 1000
    colors = [plotting.BLUE if "base" in l else plotting.BLUE_LIGHT for l in labels]
    bars = ax.barh(labels[::-1], values[::-1], color=colors[::-1], height=0.6)
    for bar, v, share in zip(bars, values[::-1], table["model_share_of_perfect_pct"].to_numpy()[::-1]):
        ax.annotate(f"{v:.1f} k€  (model: {share:.0f} % of perfect)", (v, bar.get_y() + bar.get_height() / 2),
                    xytext=(4, 0), textcoords="offset points", va="center", fontsize=8.5, color=plotting.TEXT)
    ax.set_xlim(0, values.max() * 1.6)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=plotting.GRID, linewidth=0.8)
    plotting.finish(fig, ax, "The forecast pays under every assumption",
                    "Extra profit of the model forecast over yesterday's prices per MW, Nov 2025 - Oct 2026; "
                    "one assumption changed at a time", "Extra profit (thousand € per year)", "", path)


def main():
    f = pd.read_csv(config.DATA_PROCESSED / "price_forecasts.csv", index_col="time_utc", parse_dates=True)
    q = pd.read_csv(config.DATA_PROCESSED / "price_intervals.csv", index_col="time_utc", parse_dates=True)
    for frame in (f, q):
        if frame.index.tz is None:
            frame.index = frame.index.tz_localize("UTC")
    q = q.reindex(f.index)
    dates = pd.Index(f.index.tz_convert(config.LOCAL_TZ).strftime("%Y-%m-%d"))
    actual = f["actual"].to_numpy()
    base = battery.Battery()

    # (a) cautious planning with the forecast ranges
    rows = {}
    for caution in CAUTION_LEVELS:
        buy, sell = battery.cautious_prices(q["median"].to_numpy(), q["low"].to_numpy(), q["high"].to_numpy(),
                                            caution)
        daily = battery.backtest(buy, actual, dates, base, sell)
        risk = battery.risk_profile(daily["profit_eur"])
        rows[caution] = {"profit_last_12_months_eur": last_12_months(daily)["profit_eur"].sum(),
                         "discharged_mwh_per_day": daily["discharged_mwh"].mean(), **risk.to_dict()}
    caution_table = pd.DataFrame(rows).T
    caution_table.index.name = "caution"
    print("=== 1. Cautious planning with the 80 % ranges (all days Jan 2025 - Oct 2026 unless stated) ===")
    print(caution_table.round(2).to_string())

    # (b) sensitivity to the battery assumptions
    variants = {
        "base: 2 h, 88 %, 10 €/MWh": base,
        "1-hour battery (1 MWh)": replace(base, energy_mwh=1.0),
        "4-hour battery (4 MWh)": replace(base, energy_mwh=4.0),
        "efficiency 80 %": replace(base, round_trip_efficiency=0.80),
        "efficiency 92 %": replace(base, round_trip_efficiency=0.92),
        "no wear cost": replace(base, cost_eur_per_mwh=0.0),
        "wear cost 25 €/MWh": replace(base, cost_eur_per_mwh=25.0),
    }
    plans = {"perfect": actual, "model": f["model_weather_forecast"].to_numpy(),
             "yesterday": f["same_hour_yesterday"].to_numpy()}
    rows = {}
    for label, b in variants.items():
        print(f"  {label} ...", flush=True)
        profit = {name: battery.backtest(plan, actual, dates, b)["profit_eur"] for name, plan in plans.items()}
        last = {name: last_12_months(p.to_frame())["profit_eur"].sum() for name, p in profit.items()}
        rows[label] = {"perfect_eur": last["perfect"], "model_eur": last["model"], "yesterday_eur": last["yesterday"],
                       "extra_vs_yesterday_eur": last["model"] - last["yesterday"],
                       "model_share_of_perfect_pct": 100 * profit["model"].sum() / profit["perfect"].sum()}
    sensitivity = pd.DataFrame(rows).T
    print("\n=== 2. Sensitivity: profit Nov 2025 - Oct 2026 (€), one assumption changed at a time ===")
    print(sensitivity.round(1).to_string())

    plot_caution(caution_table, config.FIGURES / "fig18_cautious_battery_planning.png")
    plot_sensitivity(sensitivity, config.FIGURES / "fig19_battery_sensitivity.png")
    print(f"\nFigures saved to {config.FIGURES.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
