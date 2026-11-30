"""Phase 3, step 1: forecast tomorrow's hourly prices with information available before the auction closes.

Compares naive benchmarks with a gradient-boosting model in four versions:
    no weather               prices, calendar and fuel-cost level only
    forecast 48 h ahead      + weather forecast made on D-2, certainly available at gate closure  <- the real model
    forecast 24 h ahead      + weather forecast made 24 h before each hour; for afternoon and evening hours this
                               is after gate closure, so slightly optimistic
    perfect weather          + the weather that actually happened (ERA5): not possible in practice
All versions are tested walk-forward, month by month, on the same hours.

Run from the project folder:  python scripts/08_price_forecast.py   (needs step 4; takes about 2-3 minutes)
"""
import pandas as pd

from wdpt import config, dataset, features, plotting, price_model

pd.set_option("display.width", 220)

MODELS = {"model_no_weather": None, "model_weather_forecast": "fc48", "model_forecast_24h": "fc",
          "model_perfect_weather": "era5"}
LABELS = {
    "same_hour_yesterday": "Same hour yesterday",
    "same_hour_last_week": "Same hour last week",
    "naive_weekly_mix": "Naive weekly mix",
    "model_no_weather": "Model, no weather",
    "model_weather_forecast": "Model + weather forecast (48 h ahead)",
    "model_forecast_24h": "Model + forecast 24 h ahead (optimistic)",
    "model_perfect_weather": "Model + perfect weather (ERA5)",
}


def plot_mae(table, path):
    fig, ax = plotting.new_figure(9, 5.2)
    order = list(LABELS)
    values = table.loc[order, "MAE"]
    colors = [plotting.CONTEXT_GRAY] * 3 + [plotting.BLUE_LIGHT, plotting.BLUE] + [plotting.CONTEXT_GRAY] * 2
    bars = ax.barh([LABELS[k] for k in order][::-1], values[::-1], color=colors[::-1], height=0.6)
    for bar, v in zip(bars, values[::-1]):
        ax.annotate(f"{v:.1f}", (v, bar.get_y() + bar.get_height() / 2), xytext=(4, 0),
                    textcoords="offset points", va="center", fontsize=8.5, color=plotting.TEXT)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=plotting.GRID, linewidth=0.8)
    cut = 100 * (1 - table.loc["model_weather_forecast", "MAE"] / table.loc["same_hour_yesterday", "MAE"])
    plotting.finish(fig, ax, f"With weather forecasts, the error is {cut:.0f} % lower than the naive forecast",
                    "Mean absolute error of hourly day-ahead price forecasts, Germany-Luxembourg, "
                    "January 2025 - October 2026, walk-forward",
                    "Mean absolute error (€/MWh)", "", path)


def plot_monthly(monthly, path):
    fig, ax = plotting.new_figure(9, 4.8)
    x = pd.to_datetime(monthly.index)
    ax.plot(x, monthly["same_hour_yesterday"], color=plotting.CONTEXT_GRAY, linewidth=2,
            label=LABELS["same_hour_yesterday"])
    ax.plot(x, monthly["model_weather_forecast"], color=plotting.BLUE, linewidth=2.2, marker="o", markersize=4,
            label=LABELS["model_weather_forecast"])
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    better = int((monthly["model_weather_forecast"] < monthly["same_hour_yesterday"]).sum())
    plotting.finish(fig, ax, f"The model beats the naive forecast in {better} of {len(monthly)} months",
                    "Monthly mean absolute error of hourly day-ahead price forecasts (€/MWh)",
                    "", "€/MWh", path)


def main():
    df = dataset.read_processed("master_hourly.csv")
    feature_sets = {name: features.build_features(df, weather) for name, weather in MODELS.items()}

    # the same hours for every forecast: both forecast archives and a week of price history must exist
    base = feature_sets["model_weather_forecast"]
    needed = ["wind_index", "solar_index", "temp_index", "price_same_hour_d7", "gas_power_cost_14d"]
    usable = (base[needed].notna().all(axis=1)
              & feature_sets["model_forecast_24h"][["wind_index", "solar_index", "temp_index"]].notna().all(axis=1)
              & df["price_eur_mwh"].notna())
    months = pd.Series(df.index.tz_convert(config.LOCAL_TZ).strftime("%Y-%m"), index=df.index)[usable]
    target = df.loc[usable, "price_eur_mwh"]
    test_months = sorted(m for m in months.unique() if m >= config.PRICE_TEST_START)
    print(f"Training data from {months.iloc[0]}; test months {test_months[0]} to {test_months[-1]} "
          f"({len(test_months)} months, each forecast with a model trained only on earlier months)")

    forecasts = {}
    for name in MODELS:
        print(f"  walk-forward: {LABELS[name]} ...", flush=True)
        forecasts[name] = price_model.walk_forward(feature_sets[name][usable], target, months, test_months)
    forecasts = pd.DataFrame(forecasts)
    naive = price_model.naive_forecasts(base[usable]).loc[forecasts.index]
    forecasts = pd.concat([naive, forecasts], axis=1)
    actual = target.loc[forecasts.index]

    table = price_model.errors(forecasts, actual)
    best_naive = table.loc[list(naive.columns), "MAE"].min()
    table["MAE_vs_best_naive_pct"] = 100 * (table["MAE"] / best_naive - 1)
    print(f"\n=== 1. Forecast errors, {test_months[0]} to {test_months[-1]} ({len(actual):,} hours) ===")
    print(table.round(1).to_string())

    monthly = price_model.monthly_mae(forecasts, actual)
    print("\n=== 2. Mean absolute error by month (€/MWh) ===")
    print(monthly.round(1).to_string())

    out = config.DATA_PROCESSED / "price_forecasts.csv"
    forecasts.assign(actual=actual).to_csv(out)
    print(f"\nForecasts saved to {out.relative_to(config.ROOT)}")

    plot_mae(table, config.FIGURES / "fig09_forecast_error_by_model.png")
    plot_monthly(monthly, config.FIGURES / "fig10_forecast_error_by_month.png")
    print(f"Figures saved to {config.FIGURES.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
