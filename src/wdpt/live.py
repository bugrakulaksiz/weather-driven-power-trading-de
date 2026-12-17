"""Live day-ahead price forecasts with a public, time-stamped track record.

Every morning (GitHub Actions, before the auction closes at 12:00 Berlin time) the forecast for tomorrow is made with
the same model as in the backtest and committed to the repository; the commit time proves that it was made before the
prices were known. Later runs score the forecasts against the actual prices.

Data used on each run:
  - the published hourly table (2019 - October 2026) for training,
  - prices and generation since LIVE_START_DATE, downloaded fresh from Energy-Charts,
  - the weather forecast made 48 hours before each hour (Open-Meteo previous runs, ECMWF IFS), from LIVE_START_DATE
    up to the end of tomorrow. For tomorrow's hours this forecast was made two days earlier, so it was certainly
    available before the auction, exactly as in training.
"""
import gzip
import shutil

import numpy as np
import pandas as pd

from . import config, dataset, energy_charts, features, price_model, weather

GATE_CLOSURE_HOUR = 12          # local time on the day before delivery
WEATHER_COLS = ["wind_index", "wind_index_onshore", "wind_index_offshore", "solar_index", "temp_index"]
MARKET_COLS = ["price_eur_mwh", "load_gw", "wind_gw", "solar_gw", "residual_load_gw"]


def gate_closure_utc(delivery_date):
    local = pd.Timestamp(delivery_date) - pd.Timedelta(days=1) + pd.Timedelta(hours=GATE_CLOSURE_HOUR)
    return local.tz_localize(config.LOCAL_TZ).tz_convert("UTC")


def choose_target(now, tomorrow_prices_known):
    """The delivery day to forecast now: tomorrow while its auction is still open; after it has closed, the day
    after tomorrow as soon as tomorrow's prices are published (they are needed as "yesterday's prices"). None in
    the short gap between the two. Scheduled runs on GitHub can start hours late, so this keeps every run useful."""
    today = pd.Timestamp(now).tz_convert(config.LOCAL_TZ).normalize().tz_localize(None)
    tomorrow = (today + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    if pd.Timestamp(now) < gate_closure_utc(tomorrow):
        return tomorrow
    if tomorrow_prices_known:
        return (today + pd.Timedelta(days=2)).strftime("%Y-%m-%d")
    return None


def delivery_hours(delivery_date):
    """The UTC hours of one local delivery day (23, 24 or 25 of them)."""
    start = pd.Timestamp(delivery_date).tz_localize(config.LOCAL_TZ)
    end = (pd.Timestamp(delivery_date) + pd.Timedelta(days=1)).tz_localize(config.LOCAL_TZ)
    return pd.date_range(start, end, freq="1h", inclusive="left").tz_convert("UTC").rename("time_utc")


def published_table():
    table = config.DATA_PROCESSED / "master_hourly.csv"
    if not table.exists():
        table.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(config.ROOT / "data" / "published" / "master_hourly.csv.gz", "rb") as src, \
                open(table, "wb") as dst:
            shutil.copyfileobj(src, dst)
    return dataset.read_processed("master_hourly.csv")


def market_with_cache(end, download=None):
    """Recent prices and generation, kept in live/data/market_hourly.csv so that each run only downloads the last
    few days (Energy-Charts answers small requests much faster). The stored file is also a record of the inputs."""
    download = download or energy_charts.download_range
    path = config.LIVE_DIR / "data" / "market_hourly.csv"
    cached = None
    if path.exists():
        cached = pd.read_csv(path, index_col="time_utc", parse_dates=True)
        if cached.index.tz is None:
            cached.index = cached.index.tz_localize("UTC")
    if cached is None or cached.empty:
        starts = pd.date_range(config.LIVE_START_DATE, end, freq="14D")
    else:
        last_day = cached.index.max().tz_convert(config.LOCAL_TZ).normalize().tz_localize(None)
        starts = pd.date_range(last_day - pd.Timedelta(days=3), end, freq="14D")
    pieces = [] if cached is None else [cached]
    for s in starts:
        e = min(s + pd.Timedelta(days=13), pd.Timestamp(end))
        pieces.append(download(s.strftime("%Y-%m-%d"), e.strftime("%Y-%m-%d")))
    market = pd.concat(pieces)
    market = market[~market.index.duplicated(keep="last")].sort_index()
    path.parent.mkdir(parents=True, exist_ok=True)
    market.to_csv(path)
    return market


def weather_48h(start, end):
    """Weather indices forecast 48 hours before each hour, for all 15 points in one request."""
    suffix = "_previous_day2"
    return weather.all_points_request(
        config.OPEN_METEO_PREVIOUS_RUNS_URL,
        {"start_date": start, "end_date": end, "models": config.FORECAST_MODEL,
         "hourly": ",".join(v + suffix for v in weather.VARIABLES)},
        "weather forecasts made 48 h ahead (15 points)", suffix=suffix)


def combine(published, recent_market, recent_weather, until):
    """One hourly table: published history + recent downloads, complete up to `until` (exclusive)."""
    hist = published[MARKET_COLS + [f"{c}_fc48" for c in WEATHER_COLS]]
    recent = recent_market[MARKET_COLS].join(recent_weather[WEATHER_COLS].add_suffix("_fc48"), how="outer")
    df = pd.concat([hist, recent[recent.index > hist.index.max()]])
    df = df[~df.index.duplicated(keep="last")]
    full = pd.date_range(df.index.min(), until, freq="1h", inclusive="left", name="time_utc")
    return dataset.add_calendar(df.reindex(full))


def forecast_day(df, delivery_date, calibration_months=config.CALIBRATION_MONTHS, alpha=config.INTERVAL_ALPHA):
    """Point forecast and calibrated 80 % range for one delivery day, trained on everything known before it."""
    f = features.build_features(df, "fc48")
    target = df["price_eur_mwh"]
    hours = delivery_hours(delivery_date)
    usable = f[["wind_index", "solar_index", "temp_index", "price_same_hour_d7", "gas_power_cost_14d"]] \
        .notna().all(axis=1)
    train = usable & target.notna() & (df.index < hours[0])
    X_test = f.loc[hours]
    if X_test[["wind_index", "solar_index", "temp_index"]].isna().any().any():
        raise RuntimeError("weather forecast for the delivery day is incomplete")

    point = price_model.fit_predict(f[train], target[train], X_test)
    quant = {q: price_model.fit_predict(f[train], target[train], X_test,
                                        dict(price_model.MODEL_PARAMS, loss="quantile", quantile=q))
             for q in (0.1, 0.5, 0.9)}

    # calibration: the quantile models' misses in the last complete months, each forecast out of sample
    months = pd.Series(df.index.tz_convert(config.LOCAL_TZ).strftime("%Y-%m"), index=df.index)
    delivery_month = pd.Timestamp(delivery_date).strftime("%Y-%m")
    cal_months = sorted(m for m in months[train].unique() if m < delivery_month)[-calibration_months:]
    misses_lo, misses_hi = [], []
    for m in cal_months:
        tr = train & (months < m)
        te = train & (months == m)
        lo = price_model.fit_predict(f[tr], target[tr], f[te], dict(price_model.MODEL_PARAMS, loss="quantile",
                                                                    quantile=0.1))
        hi = price_model.fit_predict(f[tr], target[tr], f[te], dict(price_model.MODEL_PARAMS, loss="quantile",
                                                                    quantile=0.9))
        lo, hi = np.minimum(lo, hi), np.maximum(lo, hi)
        misses_lo.append(lo - target[te])
        misses_hi.append(target[te] - hi)
    misses_lo, misses_hi = pd.concat(misses_lo), pd.concat(misses_hi)
    level = min(1.0, (1 - alpha / 2) * (1 + 1 / len(misses_lo)))
    q = np.sort(np.column_stack([quant[0.1], quant[0.5], quant[0.9]]), axis=1)
    out = pd.DataFrame({
        "local_time": hours.tz_convert(config.LOCAL_TZ).strftime("%Y-%m-%d %H:%M"),
        "forecast_eur_mwh": point.to_numpy(),
        "low_80_eur_mwh": q[:, 0] - np.quantile(misses_lo, level),
        "median_eur_mwh": q[:, 1],
        "high_80_eur_mwh": q[:, 2] + np.quantile(misses_hi, level),
        "naive_same_hour_yesterday": X_test["price_same_hour_d1"].to_numpy(),
    }, index=hours)
    return out.round(2), cal_months


def score(forecast_files, actual_prices):
    """One row per delivery day with complete actual prices: errors of the forecast and of the naive benchmark."""
    rows = []
    for path in sorted(forecast_files):
        fc = pd.read_csv(path, index_col="time_utc", parse_dates=True)
        if fc.index.tz is None:
            fc.index = fc.index.tz_localize("UTC")
        actual = actual_prices.reindex(fc.index)
        if actual.isna().any():
            continue                                   # not delivered yet, or prices missing
        day = path.stem
        created = pd.Timestamp(fc["created_utc"].iloc[0]).tz_localize("UTC")
        inside = (actual >= fc["low_80_eur_mwh"]) & (actual <= fc["high_80_eur_mwh"])
        rows.append({
            "delivery_date": day,
            "created_utc": created.strftime("%Y-%m-%d %H:%M"),
            "before_gate_closure": bool(created < gate_closure_utc(day)),
            "mae_model": (fc["forecast_eur_mwh"] - actual).abs().mean(),
            "mae_naive": (fc["naive_same_hour_yesterday"] - actual).abs().mean(),
            "inside_80_pct": 100 * inside.mean(),
            "range_width": (fc["high_80_eur_mwh"] - fc["low_80_eur_mwh"]).mean(),
            "mean_price": actual.mean(),
        })
    return pd.DataFrame(rows)
