"""Dunkelflaute ("dark doldrums"): winter days with very little wind and little sun.

Events are defined from the weather (ERA5), not from generation, so the definition does not depend on how many
turbines and panels were installed in a given year:
    a Dunkelflaute day is a day in November-February whose daily mean wind index (100 m wind speed at the
    15 wind points) is below WIND_THRESHOLD_MS; an event is two or more such days in a row.
Prices are compared with the median price of the surrounding 31 days, so that events in years with expensive gas
(2022, 2026) and cheap gas (2019, 2020) can be compared.
"""
import pandas as pd

WINTER_MONTHS = (11, 12, 1, 2)
WIND_THRESHOLD_MS = 5.0          # about the 10th percentile of winter days 2019-2026
MIN_EVENT_DAYS = 2
WIND_BINS = [0, 4, 5, 6, 8, 10, 12, 25]


def daily_table(df):
    """Daily means (local calendar days) of the columns needed here, plus the price relative to its surroundings."""
    agg = {
        "price_eur_mwh": "mean", "load_gw": "mean", "wind_gw": "mean", "solar_gw": "mean",
        "residual_load_gw": "mean", "gas_gw": "mean", "hard_coal_gw": "mean", "lignite_gw": "mean",
        "net_import_gw": "mean", "wind_index_era5": "mean", "temp_index_era5": "mean", "wind_index_fc": "mean",
        "month_local": "first",
    }
    d = df.groupby("date_local").agg({k: v for k, v in agg.items() if k in df})
    d["max_price"] = df.groupby("date_local")["price_eur_mwh"].max()
    d.index = pd.to_datetime(d.index)
    d.index.name = "date"
    d["price_vs_31d_median"] = d["price_eur_mwh"] / d["price_eur_mwh"].rolling(31, center=True, min_periods=15).median()
    return d


def flag_days(daily, column="wind_index_era5", threshold=WIND_THRESHOLD_MS):
    return daily["month_local"].isin(WINTER_MONTHS) & (daily[column] < threshold)


def find_events(daily, flags, min_days=MIN_EVENT_DAYS):
    """One row per event: consecutive flagged days (a gap of one calendar day ends an event)."""
    days = daily.index.to_series()
    new_block = (~flags) | (days.diff() != pd.Timedelta("1D"))
    block = (new_block | ~flags.shift(fill_value=False)).cumsum()[flags]
    sel = daily[flags]
    g = sel.groupby(block)
    events = pd.DataFrame({
        "start": g.apply(lambda s: s.index.min().date()),
        "days": g.size(),
        "wind_index_ms": g["wind_index_era5"].mean(),
        "wind_gw": g["wind_gw"].mean(),
        "residual_load_gw": g["residual_load_gw"].mean(),
        "temp_c": g["temp_index_era5"].mean(),
        "net_import_gw": g["net_import_gw"].mean(),
        "gas_gw": g["gas_gw"].mean(),
        "mean_price": g["price_eur_mwh"].mean(),
        "max_price": g["max_price"].max(),
        "price_vs_31d_median": g["price_vs_31d_median"].mean(),
    })
    events = events[events["days"] >= min_days].reset_index(drop=True)
    events.index = events.index + 1
    events.index.name = "event"
    return events


def price_by_wind(daily, bins=WIND_BINS):
    """Winter days grouped by daily mean wind index: how expensive they were relative to their surroundings."""
    w = daily[daily["month_local"].isin(WINTER_MONTHS)]
    g = w.groupby(pd.cut(w["wind_index_era5"], bins), observed=False)
    return pd.DataFrame({"days": g.size(), "price_vs_31d_median": g["price_vs_31d_median"].mean(),
                         "residual_load_gw": g["residual_load_gw"].mean()})


def forecast_detection(daily, threshold=WIND_THRESHOLD_MS):
    """Did the day-ahead forecast flag the same Dunkelflaute days as the weather that happened (ERA5)?

    hits: both flagged; misses: only ERA5; false alarms: only the forecast.
    POD (probability of detection) = hits / (hits + misses); FAR (false alarm ratio) = false alarms / (hits + false alarms)
    """
    w = daily[daily["month_local"].isin(WINTER_MONTHS) & daily["wind_index_fc"].notna()]
    obs = w["wind_index_era5"] < threshold
    fc = w["wind_index_fc"] < threshold
    hits, misses, false_alarms = int((obs & fc).sum()), int((obs & ~fc).sum()), int((~obs & fc).sum())
    return pd.Series({
        "winter_days_with_forecast": len(w),
        "first_day": str(w.index.min().date()), "last_day": str(w.index.max().date()),
        "observed_dunkelflaute_days": int(obs.sum()),
        "hits": hits, "misses": misses, "false_alarms": false_alarms,
        "POD": hits / (hits + misses) if hits + misses else float("nan"),
        "FAR": false_alarms / (hits + false_alarms) if hits + false_alarms else float("nan"),
    }, dtype=object)
