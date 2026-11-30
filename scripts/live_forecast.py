"""Live forecast: tomorrow's hourly day-ahead prices for Germany-Luxembourg, made before the auction closes.

Runs every morning on GitHub Actions (.github/workflows/live_forecast.yml) and can also be run by hand:
    python scripts/live_forecast.py
It (1) downloads recent prices, generation and weather forecasts, (2) writes tomorrow's forecast to
live/forecasts/<date>.csv, unless a forecast for that day already exists (forecasts are never revised), and
(3) scores all past forecasts against the actual prices in live/scoreboard.csv and live/README.md.
"""
import pandas as pd

from wdpt import config, energy_charts, live, plotting, weather

LIVE = config.LIVE_DIR
FORECASTS = LIVE / "forecasts"


def fill_missing_weather(wx, delivery_date):
    """Fallback if the 48-hour archive has gaps for tomorrow: use the current forecast for those hours."""
    hours = live.delivery_hours(delivery_date)
    needed = hours.append(pd.DatetimeIndex([hours[-1] + pd.Timedelta(hours=1)]))
    missing = wx.reindex(needed)[live.WEATHER_COLS].isna().any(axis=1)
    if not missing.any():
        return wx, "ECMWF IFS forecast made 48 h before each hour"
    current = weather.all_points_request(config.OPEN_METEO_FORECAST_URL,
                                         {"forecast_days": 3, "models": config.FORECAST_MODEL,
                                          "hourly": ",".join(weather.VARIABLES)}, "current weather forecast")
    wx = wx.combine_first(current[live.WEATHER_COLS])
    return wx, f"ECMWF IFS, 48 h ahead; {int(missing.sum())} hours from the current forecast"


def write_summary(board, df, tomorrow_file):
    on_time = board[board["before_gate_closure"]] if len(board) else board
    lines = ["# Live forecasts", "",
             "Every morning, before the day-ahead auction closes at 12:00 Berlin time, a GitHub Actions job forecasts "
             "the next day's 24 hourly prices for Germany-Luxembourg with the project's model and commits the "
             "forecast here. The commit time proves that the forecast was made before the prices were known; "
             "forecasts are never changed afterwards. Each later run scores them against the actual prices.", ""]
    if len(on_time):
        mae_m, mae_n = on_time["mae_model"].mean(), on_time["mae_naive"].mean()
        lines += ["## Track record", "",
                  "| Days scored | MAE model (€/MWh) | MAE naive: same hour yesterday | Improvement | Hours inside the 80 % range |",
                  "|---|---|---|---|---|",
                  f"| {len(on_time)} (from {on_time['delivery_date'].min()}) | {mae_m:.1f} | {mae_n:.1f} | "
                  f"{100 * (1 - mae_m / mae_n):.0f} % | {on_time['inside_80_pct'].mean():.0f} % |", "",
                  "![Latest forecasts](latest.png)", "", "## Last 14 days", "",
                  "| Delivery day | Made (UTC) | MAE model | MAE naive | Inside 80 % range | Mean price |",
                  "|---|---|---|---|---|---|"]
        for _, r in on_time.tail(14).iloc[::-1].iterrows():
            lines.append(f"| {r['delivery_date']} | {r['created_utc']} | {r['mae_model']:.1f} | {r['mae_naive']:.1f} | "
                         f"{r['inside_80_pct']:.0f} % | {r['mean_price']:.1f} |")
        late = len(board) - len(on_time)
        if late:
            lines += ["", f"{late} forecast(s) made after gate closure are excluded from the track record."]
    else:
        lines += ["No delivery day has been scored yet."]
    if tomorrow_file is not None and tomorrow_file.exists():
        t = pd.read_csv(tomorrow_file)
        lo, hi = t["forecast_eur_mwh"].idxmin(), t["forecast_eur_mwh"].idxmax()
        lines += ["", f"## Latest forecast: {tomorrow_file.stem}", "",
                  f"Mean {t['forecast_eur_mwh'].mean():.1f} €/MWh; cheapest hour {t['local_time'][lo][-5:]} "
                  f"({t['forecast_eur_mwh'][lo]:.1f} €/MWh), most expensive {t['local_time'][hi][-5:]} "
                  f"({t['forecast_eur_mwh'][hi]:.1f} €/MWh). File: [`forecasts/{tomorrow_file.name}`]"
                  f"(forecasts/{tomorrow_file.name})."]
    lines += ["", "Method: see the main [README](../README.md), section 3. Data: Energy-Charts.info (Fraunhofer ISE), "
              "Bundesnetzagentur | SMARD.de, Open-Meteo.com (ECMWF IFS); CC BY 4.0.", ""]
    (LIVE / "README.md").write_text("\n".join(lines), encoding="utf-8")


def update_main_readme(board):
    """Rewrite the live box at the top of the main README (between the LIVE-START and LIVE-END markers)."""
    readme = config.ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    start, end = "<!-- LIVE-START -->", "<!-- LIVE-END -->"
    if start not in text or end not in text:
        return
    on_time = board[board["before_gate_closure"]] if len(board) else board
    if len(on_time):
        mae_m, mae_n = on_time["mae_model"].mean(), on_time["mae_naive"].mean()
        body = (f"> **Live track record: {len(on_time)} days since {on_time['delivery_date'].min()}.** Every morning "
                f"before the auction closes, the model forecasts the next day's prices and commits the forecast with a "
                f"time stamp. So far: mean absolute error **{mae_m:.1f} €/MWh** against {mae_n:.1f} for the naive "
                f"benchmark (**{100 * (1 - mae_m / mae_n):.0f} % lower**); the actual price fell inside the 80 % range "
                f"in {on_time['inside_80_pct'].mean():.0f} % of hours. Updated daily, last delivery day scored: "
                f"{on_time['delivery_date'].max()} ([details and chart](live/README.md)).")
    else:
        body = ("> **Live track record.** Since 1 December 2026 the model forecasts the next day's prices every morning "
                "before the auction closes and commits each forecast with a time stamp; later runs score it against "
                "the actual prices ([details](live/README.md)).")
    before, rest = text.split(start, 1)
    after = rest.split(end, 1)[1]
    readme.write_text(before + start + "\n" + body + "\n" + end + after, encoding="utf-8")


def plot_latest(files, actual, path):
    frames = [pd.read_csv(p, index_col="time_utc", parse_dates=True) for p in sorted(files)[-8:]]
    if not frames:
        return
    fc = pd.concat(frames)
    if fc.index.tz is None:
        fc.index = fc.index.tz_localize("UTC")
    fc = fc.reindex(pd.date_range(fc.index.min(), fc.index.max(), freq="1h", name="time_utc"))   # gaps stay empty
    x = fc.index.tz_convert(config.LOCAL_TZ)
    fig, ax = plotting.new_figure(9, 4.6)
    ax.fill_between(x, fc["low_80_eur_mwh"], fc["high_80_eur_mwh"], color=plotting.BLUE_LIGHT, alpha=0.6,
                    linewidth=0, label="80 % range")
    ax.plot(x, fc["forecast_eur_mwh"], color=plotting.BLUE, linewidth=1.8, label="Forecast (made the day before)")
    act = actual.reindex(fc.index)
    ax.plot(x, act, color=plotting.TEXT, linewidth=1.6, label="Actual price")
    ax.axhline(0, color=plotting.TEXT_2, linewidth=0.8)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    import matplotlib.dates as mdates
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b", tz=x.tz))
    plotting.finish(fig, ax, "Live forecasts: the last days and tomorrow",
                    "Hourly day-ahead price, Germany-Luxembourg; each day forecast before the auction closed",
                    "", "€/MWh", path)


def main(now=None, dry_run=False):
    """dry_run: compute and print, but write nothing (for testing; then `now` may be set to any time)."""
    now = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
    today = now.tz_convert(config.LOCAL_TZ).normalize().tz_localize(None)
    delivery = (today + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    after = (today + pd.Timedelta(days=2)).strftime("%Y-%m-%d")
    FORECASTS.mkdir(parents=True, exist_ok=True)
    out = FORECASTS / f"{delivery}.csv"
    print(f"Now {now:%Y-%m-%d %H:%M} UTC; delivery day {delivery}; gate closure {live.gate_closure_utc(delivery)}")

    market = energy_charts.download_range(config.LIVE_START_DATE, delivery)
    wx = live.weather_48h(config.LIVE_START_DATE, after)
    wx, source = fill_missing_weather(wx, delivery)
    until = live.delivery_hours(delivery)[-1] + pd.Timedelta(hours=1)
    df = live.combine(live.published_table(), market, wx, until)

    if out.exists():
        print(f"A forecast for {delivery} already exists; it is not changed.")
    elif now >= live.gate_closure_utc(delivery):
        print("The auction for tomorrow has already closed; no forecast is made.")
    else:
        fc, cal = live.forecast_day(df, delivery)
        fc["created_utc"] = now.strftime("%Y-%m-%d %H:%M")
        fc["weather"] = source
        if dry_run:
            print("DRY RUN - nothing is written")
            print(fc[["local_time", "forecast_eur_mwh", "low_80_eur_mwh", "high_80_eur_mwh"]].to_string(index=False))
            return
        fc.to_csv(out)
        print(f"Forecast written to live/forecasts/{out.name} (range calibrated on {', '.join(cal)})")
        print(fc[["local_time", "forecast_eur_mwh", "low_80_eur_mwh", "high_80_eur_mwh"]].to_string(index=False))

    files = sorted(FORECASTS.glob("*.csv"))
    board = live.score(files, df["price_eur_mwh"])
    board.round(2).to_csv(LIVE / "scoreboard.csv", index=False)
    plot_latest(files, df["price_eur_mwh"], LIVE / "latest.png")
    write_summary(board, df, out if out.exists() else None)
    update_main_readme(board)
    print(f"Scored days: {len(board)}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="compute and print only, write nothing")
    parser.add_argument("--now", help="pretend time (UTC), only together with --dry-run")
    args = parser.parse_args()
    if args.now and not args.dry_run:
        parser.error("--now is only allowed with --dry-run: real forecasts must carry their real time")
    main(pd.Timestamp(args.now, tz="UTC") if args.now else None, dry_run=args.dry_run)
