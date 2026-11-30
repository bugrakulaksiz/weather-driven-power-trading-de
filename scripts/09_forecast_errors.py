"""Phase 3, step 2: where and when the price forecast goes wrong.

Run from the project folder:  python scripts/09_forecast_errors.py   (needs step 8: data/processed/price_forecasts.csv)
"""
import matplotlib.dates as mdates
import pandas as pd

from wdpt import config, plotting, price_model

pd.set_option("display.width", 220)
MODEL = "model_weather_forecast"
NAIVE = "same_hour_yesterday"


def plot_by_hour(table, path):
    fig, ax = plotting.new_figure(9, 4.8)
    ax.plot(table.index, table["naive_MAE"], color=plotting.CONTEXT_GRAY, linewidth=2, marker="o", markersize=4,
            label="Same hour yesterday")
    ax.plot(table.index, table["model_MAE"], color=plotting.BLUE, linewidth=2.2, marker="o", markersize=4,
            label="Model + weather forecast (48 h ahead)")
    ax.set_xticks(range(0, 24, 2), [f"{h:02d}" for h in range(0, 24, 2)])
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, fontsize=8.5, loc="lower center")
    plotting.finish(fig, ax, "The model helps most in the daytime, when wind and solar decide the price",
                    "Mean absolute error by hour of the day (German local time), January 2025 - October 2026",
                    "Hour of the day (start of hour)", "€/MWh", path)


def plot_week(f, start, path):
    end = start + pd.Timedelta(days=7)
    local = f.index.tz_convert(config.LOCAL_TZ).tz_localize(None)
    sel = f[(local >= start) & (local < end)]
    x = sel.index.tz_convert(config.LOCAL_TZ)
    fig, ax = plotting.new_figure(9, 4.8)
    ax.plot(x, sel["actual"], color=plotting.TEXT, linewidth=1.8, label="Actual price")
    ax.plot(x, sel[MODEL], color=plotting.BLUE, linewidth=1.8, label="Model forecast (made the day before)")
    ax.plot(x, sel[NAIVE], color=plotting.CONTEXT_GRAY, linewidth=1.4, label="Same hour yesterday")
    ax.axhline(0, color=plotting.TEXT_2, linewidth=0.8)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d %b", tz=x.tz))
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    mae = (sel[MODEL] - sel["actual"]).abs().mean()
    plotting.finish(fig, ax, "A typical week of forecasts",
                    f"Hourly day-ahead prices, week of {start:%d %B %Y}: the week whose model error ({mae:.1f} €/MWh) "
                    "is closest to the median week", "", "€/MWh", path)


def main():
    f = pd.read_csv(config.DATA_PROCESSED / "price_forecasts.csv", index_col="time_utc", parse_dates=True)
    if f.index.tz is None:
        f.index = f.index.tz_localize("UTC")

    by_hour = price_model.errors_by_hour(f[MODEL], f[NAIVE], f["actual"])
    print("=== 1. Errors by hour of the day (€/MWh; bias > 0 means the forecast was too high) ===")
    print(by_hour.round(1).T.to_string())

    print("\n=== 2. Errors by price regime ===")
    print(price_model.errors_by_regime(f[MODEL], f[NAIVE], f["actual"]).round(1).to_string())

    daily = (f[MODEL] - f["actual"]).groupby(f.index.tz_convert(config.LOCAL_TZ).date)
    worst = pd.DataFrame({"bias": daily.mean(), "MAE": daily.apply(lambda s: s.abs().mean())}).nlargest(10, "MAE")
    print("\n=== 3. The ten days with the largest model error ===")
    print(worst.round(1).to_string())

    week = price_model.typical_week(f[MODEL], f["actual"])
    plot_by_hour(by_hour, config.FIGURES / "fig11_forecast_error_by_hour.png")
    plot_week(f, week, config.FIGURES / "fig12_typical_forecast_week.png")
    print(f"\nTypical week: {week:%Y-%m-%d}. Figures saved to {config.FIGURES.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
