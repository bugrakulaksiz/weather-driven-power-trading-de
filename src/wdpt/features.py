"""Features for the day-ahead price forecast: only information a trader has when the auction closes.

The day-ahead auction for delivery day D closes at 12:00 on day D-1. At that moment a trader knows:
  - all prices of day D-1 and earlier (they were set by the auction on D-2),
  - actual load and generation up to about D-1 morning (we only use data up to the end of D-2 or older),
  - weather forecasts for day D,
  - the calendar (hour, weekday, public holidays).
Every feature below is built so that it uses nothing later than that.

Weather can come from:
  "fc48"  the forecast made 48 hours before each hour. For every hour of day D it was made on D-2, so it was
          certainly available when the auction closed at 12:00 on D-1. This is the honest main model.
  "fc"    the forecast made 24 hours before each hour. For afternoon and evening hours of D it was made after the
          auction had closed, so it is slightly too fresh: an optimistic variant, kept for comparison.
  "era5"  the weather that actually happened: impossible in practice, shows what perfect forecasts would be worth.
  None    no weather at all: how far prices and the calendar alone get.
"""
import holidays
import pandas as pd

from . import config, market

WEATHER_COLUMNS = ["wind_index", "wind_index_onshore", "wind_index_offshore", "solar_index", "temp_index"]


def _by_day(series, dates, days_back):
    """Map a daily series onto hours: for each hour, the value of the local day `days_back` days earlier."""
    return (dates - pd.Timedelta(days=days_back)).map(series).to_numpy()


def build_features(df, weather="fc"):
    p = df["price_eur_mwh"]
    dates = pd.to_datetime(df["date_local"])
    f = pd.DataFrame(index=df.index)

    # weather for the delivery hour, and the daily mean for the delivery day
    if weather is not None:
        for col in WEATHER_COLUMNS:
            f[col] = df[f"{col}_{weather}"]
        for col in ["wind_index", "solar_index"]:
            daily = df.groupby("date_local")[f"{col}_{weather}"].mean()
            daily.index = pd.to_datetime(daily.index)
            f[f"{col}_day_mean"] = _by_day(daily, dates, 0)

    # calendar
    f["hour"] = df["hour_local"]
    f["weekday"] = df["weekday_local"]
    f["month"] = df["month_local"]
    german_holidays = holidays.Germany(years=range(config.START_YEAR, int(config.END_DATE[:4]) + 2))
    f["holiday"] = dates.dt.date.map(lambda d: d in german_holidays).astype(int).to_numpy()

    # recent prices (all known at gate closure)
    f["price_same_hour_d1"] = p.shift(24)
    f["price_same_hour_d7"] = p.shift(168)
    daily_price = p.groupby(df["date_local"])
    for stat in ["mean", "min", "max"]:
        s = getattr(daily_price, stat)()
        s.index = pd.to_datetime(s.index)
        f[f"price_{stat}_d1"] = _by_day(s, dates, 1)
    mean_7d = daily_price.mean()
    mean_7d.index = pd.to_datetime(mean_7d.index)
    f["price_level_7d"] = _by_day(mean_7d.rolling(7).mean(), dates, 1)

    # fuel cost level: implied cost of gas-fired power over the last 14 days, from data up to D-2
    in_band = (df["residual_load_gw"] >= market.GAS_BAND[0]) & (df["residual_load_gw"] < market.GAS_BAND[1])
    gas = p.where(in_band).groupby(df["date_local"]).median()
    gas.index = pd.to_datetime(gas.index)
    f["gas_power_cost_14d"] = _by_day(gas.rolling(14, min_periods=5).median(), dates, 2)

    # demand a week earlier, same hour (actual load is published, so D-7 is safely known)
    f["load_same_hour_d7"] = df["load_gw"].shift(168)
    return f


def usable_hours(df):
    """Hours that every price forecast in the project uses: both forecast archives (24 h and 48 h ahead),
    a week of price history and the fuel-cost level must exist."""
    needed = [f"{c}_{w}" for w in ("fc", "fc48") for c in ("wind_index", "solar_index", "temp_index")]
    mask = df[needed].notna().all(axis=1) & df["price_eur_mwh"].notna()
    f = build_features(df, None)
    return mask & f[["price_same_hour_d7", "gas_power_cost_14d"]].notna().all(axis=1)
