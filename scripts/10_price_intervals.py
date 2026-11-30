"""Phase 3, step 3: forecast a range for each hour, not just one number.

For every hour the model gives three values: a low (10 % quantile), a middle (median) and a high (90 % quantile)
price. Raw quantile models are usually over-confident, so the range is then calibrated with the model's own
errors in the previous three months (conformal prediction). A good 80 % range contains the actual price in about
80 % of hours and is as narrow as possible.

Run from the project folder:  python scripts/10_price_intervals.py   (needs step 4; takes about 3 minutes)
"""
import matplotlib.dates as mdates
import pandas as pd

from wdpt import config, dataset, features, plotting, price_model

pd.set_option("display.width", 220)
ALPHA = config.INTERVAL_ALPHA


def first_walk_forward_month():
    start = pd.Period(config.PRICE_TEST_START, freq="M") - config.CALIBRATION_MONTHS
    return str(start)


def plot_week(r, start, path, how_chosen):
    end = start + pd.Timedelta(days=7)
    local = r.index.tz_convert(config.LOCAL_TZ).tz_localize(None)
    sel = r[(local >= start) & (local < end)]
    x = sel.index.tz_convert(config.LOCAL_TZ)
    fig, ax = plotting.new_figure(9, 4.8)
    ax.fill_between(x, sel["low"], sel["high"], color=plotting.BLUE_LIGHT, alpha=0.6, linewidth=0,
                    label="80 % range (calibrated)")
    ax.plot(x, sel["median"], color=plotting.BLUE, linewidth=1.6, label="Median forecast")
    ax.plot(x, sel["actual"], color=plotting.TEXT, linewidth=1.6, label="Actual price")
    ax.axhline(0, color=plotting.TEXT_2, linewidth=0.8)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d %b", tz=x.tz))
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    inside = 100 * ((sel["actual"] >= sel["low"]) & (sel["actual"] <= sel["high"])).mean()
    plotting.finish(fig, ax, f"Week of {start:%d %B %Y}: {how_chosen}",
                    f"Hourly day-ahead price and the 80 % forecast range made the day before; "
                    f"actual price inside the range in {inside:.0f} % of hours", "", "€/MWh", path)


def plot_monthly_coverage(raw, calibrated, overall, path):
    fig, ax = plotting.new_figure(9, 4.8)
    x = pd.to_datetime(raw.index)
    ax.plot(x, raw, color=plotting.CONTEXT_GRAY, linewidth=2, marker="o", markersize=4, label="Raw quantile model")
    ax.plot(x, calibrated, color=plotting.BLUE, linewidth=2.2, marker="o", markersize=4,
            label="Calibrated with the last 3 months' errors")
    ax.axhline(100 * (1 - ALPHA), color=plotting.TEXT_2, linewidth=0.8, linestyle="--")
    ax.annotate("target 80 %", (x[-1], 100 * (1 - ALPHA)), xytext=(0, 4), textcoords="offset points",
                fontsize=8, color=plotting.TEXT_2, ha="right")
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, fontsize=8.5, loc="lower left")
    plotting.finish(fig, ax, f"Calibration brings the 80 % range to {overall:.0f} % overall",
                    "Hours with the actual price inside the range, by month; calibration lags sudden changes "
                    "(2026 gas price rise)",
                    "", "Hours inside the range (%)", path)


def main():
    df = dataset.read_processed("master_hourly.csv")
    usable = features.usable_hours(df)
    X = features.build_features(df, "fc48")[usable]
    y = df.loc[usable, "price_eur_mwh"]
    months = pd.Series(df.index.tz_convert(config.LOCAL_TZ).strftime("%Y-%m"), index=df.index)[usable]
    walk_months = sorted(m for m in months.unique() if m >= first_walk_forward_month())
    print(f"Quantile models walk-forward {walk_months[0]} to {walk_months[-1]}; the first "
          f"{config.CALIBRATION_MONTHS} months only provide errors for calibration")

    q = price_model.walk_forward_quantiles(X, y, months, walk_months)
    actual = y.loc[q.index]
    m = months.loc[q.index]
    low, high = price_model.calibrate_interval(q[0.1], q[0.9], actual, m, config.CALIBRATION_MONTHS, ALPHA)

    # naive benchmark: "same hour yesterday" with a range from its own errors in the last 3 months
    naive = X.loc[q.index, "price_same_hour_d1"]
    naive_low, naive_high = price_model.calibrate_interval(naive, naive, actual, m, config.CALIBRATION_MONTHS, ALPHA)

    test = (m >= config.PRICE_TEST_START).to_numpy()
    a = actual[test]
    table = pd.DataFrame({
        "Naive: same hour yesterday +- its recent errors": price_model.interval_quality(naive_low[test], naive_high[test], a, ALPHA),
        "Model: raw 10-90 % quantiles": price_model.interval_quality(q[0.1][test], q[0.9][test], a, ALPHA),
        "Model: calibrated (main)": price_model.interval_quality(low[test], high[test], a, ALPHA),
    }).T
    print(f"\n=== 1. 80 % ranges, {config.PRICE_TEST_START} to {walk_months[-1]} ({int(test.sum()):,} hours) ===")
    print(table.round(1).to_string())
    print(f"Median forecast: MAE {(q[0.5][test] - a).abs().mean():.1f} €/MWh")

    inside_raw = ((a >= q[0.1][test]) & (a <= q[0.9][test])).groupby(m[test]).mean() * 100
    inside_cal = ((a >= low[test]) & (a <= high[test])).groupby(m[test]).mean() * 100
    print("\n=== 2. Hours inside the 80 % range by month (%) ===")
    print(pd.DataFrame({"raw": inside_raw, "calibrated": inside_cal}).round(0).T.to_string())

    width = (high - low)[test]
    day_wind = X.loc[q.index, "wind_index_day_mean"][test]
    winter = X.loc[q.index, "month"][test].isin([11, 12, 1, 2])
    bins = pd.cut(day_wind, [0, 5, 7, 9, 25], labels=["<5 m/s", "5-7", "7-9", ">9 m/s"])
    by_wind = pd.DataFrame({
        "winter_width": width[winter].groupby(bins[winter], observed=False).mean(),
        "winter_hours": width[winter].groupby(bins[winter], observed=False).size(),
        "other_width": width[~winter].groupby(bins[~winter], observed=False).mean(),
        "other_hours": width[~winter].groupby(bins[~winter], observed=False).size(),
    })
    print("\n=== 3. Mean width of the range (€/MWh) by forecast daily wind (48 h ahead) ===")
    print(by_wind.round(1).to_string())

    result = pd.DataFrame({"low": low, "median": q[0.5], "high": high, "actual": actual})[test]
    out = config.DATA_PROCESSED / "price_intervals.csv"
    result.to_csv(out)
    print(f"\nRanges saved to {out.relative_to(config.ROOT)}")

    local = result.index.tz_convert(config.LOCAL_TZ).tz_localize(None)
    week = local.normalize() - pd.to_timedelta(local.day_of_week, unit="D")
    widest_week = (result["high"] - result["low"]).groupby(week).mean().idxmax()
    plot_week(result, widest_week, config.FIGURES / "fig13_forecast_range_week.png",
              "the widest forecast ranges of the test period")
    overall = 100 * ((a >= low[test]) & (a <= high[test])).mean()
    plot_monthly_coverage(inside_raw, inside_cal, overall, config.FIGURES / "fig14_range_coverage_by_month.png")
    print(f"Figures saved to {config.FIGURES.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
