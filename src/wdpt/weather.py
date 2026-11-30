"""ERA5 weather (Open-Meteo Historical Weather API) for representative points, averaged into indices.

wind_index     mean 100 m wind speed (m/s) where most wind turbines are (north and east, plus offshore)
solar_index    mean global horizontal irradiance (W/m2) where most solar panels are (south and centre)
temp_index     mean 2 m temperature (deg C) in the largest cities (drives electricity demand)
"""
import json
import time

import pandas as pd
import requests

from . import config

VARIABLES = ["wind_speed_100m", "shortwave_radiation", "temperature_2m"]

# name: (latitude, longitude, role)
POINTS = {
    "north_sea_offshore": (54.40, 6.60, "wind_offshore"),
    "baltic_offshore": (54.75, 13.80, "wind_offshore"),
    "husum": (54.48, 9.05, "wind"),
    "emden": (53.37, 7.21, "wind"),
    "rostock": (54.09, 12.10, "wind"),
    "prignitz": (53.10, 12.10, "wind"),
    "magdeburg": (52.13, 11.62, "wind"),
    "munich": (48.14, 11.58, "solar"),
    "stuttgart": (48.78, 9.18, "solar"),
    "nuremberg": (49.45, 11.08, "solar"),
    "leipzig": (51.34, 12.37, "solar"),
    "berlin": (52.52, 13.40, "city"),
    "hamburg": (53.55, 9.99, "city"),
    "cologne": (50.94, 6.96, "city"),
    "frankfurt": (50.11, 8.68, "city"),
}


def download_point(name):
    """Hourly ERA5 series for one point and the whole study period, cached in data/raw/open_meteo/."""
    path = config.DATA_RAW / "open_meteo" / f"era5_{name}.json"
    if path.exists():
        return json.loads(path.read_text())
    path.parent.mkdir(parents=True, exist_ok=True)
    lat, lon, _ = POINTS[name]
    params = {"latitude": lat, "longitude": lon,
              "start_date": f"{config.START_YEAR}-01-01", "end_date": config.END_DATE,
              "hourly": ",".join(VARIABLES), "wind_speed_unit": "ms", "timezone": "UTC", "models": "era5"}
    for attempt in range(5):
        print(f"  downloading ERA5 {name} ...", flush=True)
        response = requests.get(config.OPEN_METEO_ARCHIVE_URL, params=params, timeout=300)
        if response.status_code == 429:          # a multi-year request counts as many calls on Open-Meteo
            print("    rate limit reached, waiting 65 s", flush=True)
            time.sleep(65)
            continue
        response.raise_for_status()
        data = response.json()
        path.write_text(json.dumps(data))
        time.sleep(config.SECONDS_BETWEEN_WEATHER_CALLS)
        return data
    raise RuntimeError(f"Open-Meteo request failed 5 times for {name}")


def point_to_frame(data, suffix=""):
    """Raw Open-Meteo response -> table with a UTC time index.

    suffix: "" for ERA5; "_previous_day1" etc. for archived forecasts (the columns are renamed to the plain names).
    """
    hourly = data["hourly"]
    df = pd.DataFrame({v: pd.to_numeric(pd.Series(hourly[v + suffix]), errors="coerce").to_numpy()
                       for v in VARIABLES},
                      index=pd.to_datetime(hourly["time"]).tz_localize("UTC"))
    # Radiation is the mean of the PRECEDING hour (labelled at its end);
    # power data are labelled at the START of the hour, so shift radiation back by one hour.
    df["shortwave_radiation"] = df["shortwave_radiation"].shift(-1)
    return df


def build_indices(frames):
    """Average the points of each role into one index per hour."""
    def mean_of(roles, variable):
        cols = [frames[n][variable] for n, (_, _, role) in POINTS.items() if role in roles and n in frames]
        return pd.concat(cols, axis=1).mean(axis=1)

    idx = pd.DataFrame({
        "wind_index": mean_of({"wind", "wind_offshore"}, "wind_speed_100m"),
        "wind_index_onshore": mean_of({"wind"}, "wind_speed_100m"),
        "wind_index_offshore": mean_of({"wind_offshore"}, "wind_speed_100m"),
        "solar_index": mean_of({"solar"}, "shortwave_radiation"),
        "temp_index": mean_of({"city"}, "temperature_2m"),
    })
    idx.index.name = "time_utc"
    return idx


def build_era5_hourly():
    frames = {name: point_to_frame(download_point(name)) for name in POINTS}
    return build_indices(frames)
