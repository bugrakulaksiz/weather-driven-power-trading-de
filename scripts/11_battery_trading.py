"""Phase 4, step 1: what is a better price forecast worth in euros? A 1 MW / 2 MWh battery trades day-ahead.

Every day the battery plans its charging and discharging from a price forecast made the day before, then earns
the actual prices. Strategies:
    perfect_foresight    plans with the actual prices (impossible; the upper limit)
    model_forecast       plans with the project's forecast (weather forecast made 48 h ahead)
    model_median         plans with the median of the probabilistic forecast
    naive_yesterday      plans with yesterday's prices (same hour)
    fixed_clock_rule     no forecast: charges 12:00-14:00, discharges 18:00-20:00 every day

Run from the project folder:  python scripts/11_battery_trading.py   (needs step 8; uses step 10 if it was run;
takes about 1 minute)
"""
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from wdpt import battery, config, dataset, plotting

pd.set_option("display.width", 220)
LABELS = {"perfect_foresight": "Perfect foresight (impossible)", "model_forecast": "Model forecast",
          "model_median": "Model median", "naive_yesterday": "Yesterday's prices",
          "fixed_clock_rule": "Fixed clock rule"}


def plot_profit(summary, path):
    order = ["perfect_foresight", "model_forecast", "naive_yesterday", "fixed_clock_rule"]
    values = summary.loc[order, "profit_last_12_months_eur"] / 1000
    colors = [plotting.CONTEXT_GRAY, plotting.BLUE, plotting.BLUE_LIGHT, plotting.CONTEXT_GRAY]
    fig, ax = plotting.new_figure(9, 4.6)
    bars = ax.barh([LABELS[k] for k in order][::-1], values[::-1], color=colors[::-1], height=0.6)
    for bar, key in zip(bars, order[::-1]):
        v = summary.loc[key, "profit_last_12_months_eur"] / 1000
        share = summary.loc[key, "share_of_perfect_pct"]
        ax.annotate(f"{v:.1f} k€  ({share:.0f} % of perfect)", (v, bar.get_y() + bar.get_height() / 2),
                    xytext=(4, 0), textcoords="offset points", va="center", fontsize=8.5, color=plotting.TEXT)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=plotting.GRID, linewidth=0.8)
    ax.set_xlim(0, values.max() * 1.35)
    plotting.finish(fig, ax, "What the forecast earns: a 1 MW / 2 MWh battery in the day-ahead market",
                    "Profit after wear costs, November 2025 - October 2026; share of perfect foresight over "
                    "January 2025 - October 2026", "Profit (thousand € per year)", "", path)


def plot_extra_by_wind_change(table, path):
    fig, ax = plotting.new_figure(9, 4.6)
    ax.bar(table.index.astype(str), table["extra_eur_per_day"], color=plotting.BLUE, width=0.6)
    for i, (v, n) in enumerate(zip(table["extra_eur_per_day"], table["days"])):
        ax.annotate(f"{v:.1f} €", (i, v), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8.5,
                    color=plotting.TEXT)
        ax.annotate(f"{n} days", (i, 0), xytext=(0, 4), textcoords="offset points", ha="center", fontsize=7.5,
                    color="white")
    plotting.finish(fig, ax, "The weather forecast pays most when the weather changes",
                    "Extra profit per day of the model forecast over yesterday's prices, by change in daily mean "
                    "wind generation from the day before", "Change in daily wind generation (GW)", "€ per day", path)


def plot_example_day(df_day, charge, discharge, path):
    x = df_day.index.tz_convert(config.LOCAL_TZ)
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(9, 6), dpi=150, sharex=True,
                                      gridspec_kw={"height_ratios": [1.3, 1]})
    for ax in (top, bottom):
        plotting.style_axis(ax)
    top.plot(x, df_day["actual"], color=plotting.TEXT, linewidth=1.8, marker="o", markersize=3, label="Actual price")
    top.plot(x, df_day["model_weather_forecast"], color=plotting.BLUE, linewidth=1.8, marker="o", markersize=3,
             label="Forecast made the day before")
    top.set_ylabel("€/MWh", color=plotting.TEXT_2, fontsize=9)
    top.legend(frameon=False, fontsize=8.5, loc="upper left")
    width = pd.Timedelta(minutes=50)
    bottom.bar(x, -charge, width=width, align="edge", color=plotting.ORANGE, label="Charging (buying)")
    bottom.bar(x, discharge, width=width, align="edge", color=plotting.BLUE, label="Discharging (selling)")
    bottom.axhline(0, color=plotting.TEXT_2, linewidth=0.8)
    bottom.set_ylabel("MW", color=plotting.TEXT_2, fontsize=9)
    bottom.legend(frameon=False, fontsize=8.5, loc="lower left", ncol=2)
    bottom.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M", tz=x.tz))
    profit = float((df_day["actual"].to_numpy() * (discharge - charge)).sum()
                   - config.BATTERY_COST_EUR_PER_MWH * discharge.sum())
    plotting.finish(fig, bottom, f"One trading day: {x[0]:%A %d %B %Y}",
                    f"The battery buys in the cheap hours of the forecast and sells in the expensive ones; "
                    f"profit at actual prices {profit:.0f} €", "Hour (local time)", "MW", path)


def main():
    f = pd.read_csv(config.DATA_PROCESSED / "price_forecasts.csv", index_col="time_utc", parse_dates=True)
    intervals_file = config.DATA_PROCESSED / "price_intervals.csv"
    q = pd.read_csv(intervals_file, index_col="time_utc", parse_dates=True) if intervals_file.exists() else None
    for frame in (f, q):
        if frame is not None and frame.index.tz is None:
            frame.index = frame.index.tz_localize("UTC")
    local = f.index.tz_convert(config.LOCAL_TZ)
    dates = pd.Index(local.strftime("%Y-%m-%d"))
    actual = f["actual"].to_numpy()
    b = battery.Battery()
    print(f"Battery: {b.power_mw} MW / {b.energy_mwh} MWh, round-trip efficiency {b.round_trip_efficiency:.0%}, "
          f"wear cost {b.cost_eur_per_mwh} €/MWh discharged; {dates.nunique()} days")

    plans = {"perfect_foresight": actual, "model_forecast": f["model_weather_forecast"].to_numpy(),
             "naive_yesterday": f["same_hour_yesterday"].to_numpy()}
    if q is not None:                       # the median of the probabilistic forecast (step 10), if available
        plans["model_median"] = q["median"].reindex(f.index).to_numpy()
    daily = {}
    for name, plan in plans.items():
        print(f"  {LABELS[name]} ...", flush=True)
        daily[name] = battery.backtest(plan, actual, dates, b)
    charge, discharge = battery.fixed_clock_schedule(local.hour, b)
    daily["fixed_clock_rule"] = battery.settle(charge, discharge, actual, dates, b)

    summary = battery.summarise(daily, b)
    print("\n=== 1. Profit after wear costs (€) ===")
    print(summary.round(1).to_string())

    monthly = pd.DataFrame({k: v["profit_eur"] for k, v in daily.items()})
    monthly = monthly.groupby(pd.Index(monthly.index).str[:7]).sum()
    print("\n=== 2. Profit by month (€) ===")
    print(monthly.round(0).to_string())

    df = dataset.read_processed("master_hourly.csv")
    wind = df.groupby("date_local")["wind_gw"].mean()
    change = wind.diff().abs().rename("wind_change_gw")
    extra = (daily["model_forecast"]["profit_eur"] - daily["naive_yesterday"]["profit_eur"]).rename("extra")
    joined = pd.concat([change, extra], axis=1, join="inner")
    bins = pd.cut(joined["wind_change_gw"], [0, 2, 5, 10, 50], labels=["0-2", "2-5", "5-10", ">10"])
    by_change = pd.DataFrame({"extra_eur_per_day": joined.groupby(bins, observed=False)["extra"].mean(),
                              "days": joined.groupby(bins, observed=False).size()})
    print("\n=== 3. Extra profit of the model over yesterday's prices, by day-to-day change in wind generation ===")
    print(by_change.round(1).to_string())

    out = config.DATA_PROCESSED / "battery_daily_profit.csv"
    pd.DataFrame({k: v["profit_eur"] for k, v in daily.items()}).to_csv(out)
    print(f"\nDaily profits saved to {out.relative_to(config.ROOT)}")

    plot_profit(summary, config.FIGURES / "fig15_battery_profit_by_strategy.png")
    plot_extra_by_wind_change(by_change, config.FIGURES / "fig16_forecast_value_by_wind_change.png")
    model_daily = daily["model_forecast"]["profit_eur"]
    example = (model_daily - model_daily.median()).abs().idxmin()          # a typical day, not a lucky one
    rows = (dates == example)
    c, d = battery.plan_day(f.loc[rows, "model_weather_forecast"].to_numpy(), b)
    plot_example_day(f.loc[rows], c, d, config.FIGURES / "fig17_battery_example_day.png")
    print(f"Example day: {example} (median daily profit). Figures saved to {config.FIGURES.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
