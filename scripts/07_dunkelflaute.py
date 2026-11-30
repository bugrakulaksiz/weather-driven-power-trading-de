"""Phase 2, step 3: Dunkelflaute events - calm, dark winter days - and what they do to the price.
Also checks whether the day-ahead weather forecast saw them coming.

Run from the project folder:  python scripts/07_dunkelflaute.py   (needs step 4)
Figures are saved to figures/.
"""
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from wdpt import config, dataset, dunkelflaute, plotting

pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)

SOURCE = ("Data: Energy-Charts.info (Fraunhofer ISE), Bundesnetzagentur | SMARD.de; "
          "ERA5 via Open-Meteo.com (Copernicus Climate Change Service)")


def plot_event(df, start, end, path):
    sel = df.loc[start:end]
    x = sel.index.tz_convert(config.LOCAL_TZ)
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(9, 6.2), dpi=150, sharex=True,
                                      gridspec_kw={"height_ratios": [1.2, 1]})
    for ax in (top, bottom):
        plotting.style_axis(ax)
    top.plot(x, sel["load_gw"], color=plotting.TEXT_2, linewidth=1.4, label="Load")
    top.plot(x, sel["wind_gw"], color=plotting.BLUE, linewidth=2, label="Wind")
    top.plot(x, sel["solar_gw"], color=plotting.ORANGE, linewidth=2, label="Solar")
    top.set_ylabel("GW", color=plotting.TEXT_2, fontsize=9)
    top.legend(frameon=False, fontsize=8.5, loc="center", ncol=3)
    bottom.plot(x, sel["price_eur_mwh"], color=plotting.TEXT, linewidth=1.6)
    peak = sel["price_eur_mwh"].idxmax()
    bottom.annotate(f"{sel['price_eur_mwh'].max():.0f} €/MWh, {peak.tz_convert(config.LOCAL_TZ):%d %b %H:%M}",
                    (peak.tz_convert(config.LOCAL_TZ), sel["price_eur_mwh"].max()),
                    xytext=(8, -6), textcoords="offset points", fontsize=8.5, color=plotting.TEXT)
    bottom.set_ylabel("Day-ahead price (€/MWh)", color=plotting.TEXT_2, fontsize=9)
    bottom.xaxis.set_major_formatter(mdates.DateFormatter("%d %b", tz=x.tz))
    plotting.finish(fig, bottom, "A Dunkelflaute: wind collapses, the price jumps",
                    f"Hourly values, Germany, {pd.Timestamp(start):%d %b} - {pd.Timestamp(end):%d %b %Y} "
                    "(local time)", "", "Day-ahead price (€/MWh)", path, source=SOURCE)


def plot_price_by_wind(table, path):
    fig, ax = plotting.new_figure(9, 4.8)
    labels = []
    for interval in table.index:
        left, right = int(interval.left), int(interval.right)
        labels.append(f"<{right}" if left == 0 else (f">{left}" if right >= 25 else f"{left}-{right}"))
    ax.bar(labels, table["price_vs_31d_median"], color=plotting.BLUE, width=0.6)
    for i, (v, n) in enumerate(zip(table["price_vs_31d_median"], table["days"])):
        ax.annotate(f"{v:.2f}", (i, v), xytext=(0, 3), textcoords="offset points", ha="center",
                    fontsize=8.5, color=plotting.TEXT)
        ax.annotate(f"{n} days", (i, 0), xytext=(0, 4), textcoords="offset points", ha="center",
                    fontsize=7.5, color="white")
    ax.axhline(1, color=plotting.TEXT_2, linewidth=0.8, linestyle="--")
    plotting.finish(fig, ax, "The calmer the winter day, the higher the price",
                    "Winter days (Nov-Feb) 2019-2026 by daily mean 100 m wind speed (ERA5, 15 points); "
                    "price relative to the median of the surrounding 31 days",
                    "Daily mean wind index (m/s)", "Price / 31-day median", path, source=SOURCE)


def main():
    df = dataset.read_processed("master_hourly.csv")
    daily = dunkelflaute.daily_table(df)
    flags = dunkelflaute.flag_days(daily)
    events = dunkelflaute.find_events(daily, flags)

    print(f"=== 1. Dunkelflaute events (Nov-Feb, daily wind index < {dunkelflaute.WIND_THRESHOLD_MS} m/s "
          f"for at least {dunkelflaute.MIN_EVENT_DAYS} days) ===")
    print(events.round(2).to_string())
    winter = daily[daily["month_local"].isin(dunkelflaute.WINTER_MONTHS)]
    print(f"\nEvent days: {int(events['days'].sum())}; price vs 31-day median on flagged days: "
          f"{winter.loc[flags[winter.index], 'price_vs_31d_median'].mean():.2f}, "
          f"on other winter days: {winter.loc[~flags[winter.index], 'price_vs_31d_median'].mean():.2f}")

    print("\n=== 2. Winter days by daily wind index ===")
    by_wind = dunkelflaute.price_by_wind(daily)
    print(by_wind.round(2).to_string())

    print("\n=== 3. Did the day-ahead forecast (ECMWF, 24 h ahead) flag the same days? ===")
    print(dunkelflaute.forecast_detection(daily).to_string())

    plot_event(df, "2024-12-08", "2024-12-16", config.FIGURES / "fig07_dunkelflaute_december_2024.png")
    plot_price_by_wind(by_wind, config.FIGURES / "fig08_price_by_winter_wind.png")
    print(f"\nFigures saved to {config.FIGURES.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
