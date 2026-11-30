"""Archived day-ahead weather FORECASTS (Open-Meteo Previous Runs API) for the same 15 points as ERA5.

Why this matters: ERA5 is the weather that actually happened, which a trader does not know when bidding.
A fair price forecast may only use what was known the day before, i.e. weather forecasts.
Here each hour gets the value that was forecast 24 hours earlier (variable suffix "_previous_day1").
The points and the indices are exactly the same as for ERA5 (see weather.py), so the two can be compared.
"""
import json
import time

import requests

from . import config
from .weather import POINTS, VARIABLES, build_indices, point_to_frame

SUFFIX = "_" + config.FORECAST_LEAD


def download_point(name):
    """Hourly day-ahead forecasts for one point, cached in data/raw/open_meteo/."""
    path = config.DATA_RAW / "open_meteo" / f"forecast_{config.FORECAST_LEAD}_{name}.json"
    if path.exists():
        return json.loads(path.read_text())
    path.parent.mkdir(parents=True, exist_ok=True)
    lat, lon, _ = POINTS[name]
    params = {"latitude": lat, "longitude": lon,
              "start_date": config.FORECAST_START_DATE, "end_date": config.END_DATE,
              "hourly": ",".join(v + SUFFIX for v in VARIABLES),
              "wind_speed_unit": "ms", "timezone": "UTC"}
    for attempt in range(5):
        print(f"  downloading forecasts {name} ...", flush=True)
        response = requests.get(config.OPEN_METEO_PREVIOUS_RUNS_URL, params=params, timeout=300)
        if response.status_code == 429:
            print("    rate limit reached, waiting 65 s", flush=True)
            time.sleep(65)
            continue
        if response.status_code == 400:          # Open-Meteo explains the problem in the "reason" field
            raise RuntimeError(f"Open-Meteo refused the request for {name}: {response.text}")
        response.raise_for_status()
        data = response.json()
        path.write_text(json.dumps(data))
        time.sleep(config.SECONDS_BETWEEN_WEATHER_CALLS)
        return data
    raise RuntimeError(f"Open-Meteo request failed 5 times for {name}")


def build_forecast_hourly():
    frames = {name: point_to_frame(download_point(name), suffix=SUFFIX) for name in POINTS}
    return build_indices(frames)
