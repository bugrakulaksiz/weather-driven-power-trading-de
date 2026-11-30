"""Join prices and generation, ERA5 weather and day-ahead weather forecasts into one hourly table.

Column naming in the joined table:
    *_gw, price_eur_mwh   Energy-Charts (what happened in the market)
    *_era5                ERA5 weather indices (the weather that actually happened)
    *_fc                  day-ahead weather forecasts (what a trader knew before the auction)
The index is UTC. Local-time calendar columns are added because demand and prices follow local clock time.
"""
import pandas as pd

from . import config, forecasts


def read_processed(name):
    df = pd.read_csv(config.DATA_PROCESSED / name, index_col="time_utc", parse_dates=True)
    if df.index.tz is None:
        df.index = df.index.tz_localize("UTC")
    return df


def add_calendar(df):
    local = df.index.tz_convert(config.LOCAL_TZ)
    df = df.copy()
    df["date_local"] = local.strftime("%Y-%m-%d")
    df["hour_local"] = local.hour
    df["weekday_local"] = local.day_of_week          # 0 = Monday
    df["month_local"] = local.month
    df["year_local"] = local.year
    df["is_weekend"] = (local.day_of_week >= 5).astype(int)
    return df


def join_sources(power, era5, forecast):
    df = (power
          .join(era5.add_suffix("_era5"), how="left")
          .join(forecast.add_suffix("_fc"), how="left"))
    df.index.name = "time_utc"
    return add_calendar(df)


def build_master():
    return join_sources(read_processed("power_hourly.csv"),
                        read_processed("weather_era5_hourly.csv"),
                        read_processed(forecasts.processed_file().name))
