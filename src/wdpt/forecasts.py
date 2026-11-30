"""Archived day-ahead weather FORECASTS (Open-Meteo Previous Runs API) for the same 15 points as ERA5.

Why this matters: ERA5 is the weather that actually happened, which a trader does not know when bidding.
A fair price forecast may only use what was known the day before, i.e. weather forecasts.
Each hour gets the value forecast a fixed time earlier: "previous_day1" = 24 hours before, "previous_day2" = 48 hours.
The points and the indices are exactly the same as for ERA5 (see weather.py), so the two can be compared.
"""
import json

import pandas as pd

from . import config
from .weather import POINTS, VARIABLES, build_indices, point_to_frame, request_open_meteo

SUFFIX = "_" + config.FORECAST_LEAD          # default lead


def suffix(lead=config.FORECAST_LEAD):
    return "_" + lead


def year_chunks(start_date, end_date):
    """Split a date range into calendar-year pieces: the server answers small requests faster."""
    start, end = pd.Timestamp(start_date), pd.Timestamp(end_date)
    chunks = []
    for year in range(start.year, end.year + 1):
        a = max(start, pd.Timestamp(f"{year}-01-01"))
        b = min(end, pd.Timestamp(f"{year}-12-31"))
        chunks.append((a.strftime("%Y-%m-%d"), b.strftime("%Y-%m-%d")))
    return chunks


def merge_chunks(parts):
    """Join the hourly arrays of several responses one after another."""
    merged = {"hourly": {key: [] for key in parts[0]["hourly"]}}
    for part in parts:
        for key, values in part["hourly"].items():
            merged["hourly"][key].extend(values)
    return merged


def cache_path(name, model, lead=config.FORECAST_LEAD):
    tag = "" if model == "best_match" else f"{model}_"
    return config.DATA_RAW / "open_meteo" / f"forecast_{lead}_{tag}{name}.json"


def download_point(name, model=config.FORECAST_MODEL, lead=config.FORECAST_LEAD):
    """Hourly day-ahead forecasts for one point, downloaded year by year, cached in data/raw/open_meteo/."""
    path = cache_path(name, model, lead)
    if path.exists():
        return json.loads(path.read_text())
    path.parent.mkdir(parents=True, exist_ok=True)
    lat, lon, _ = POINTS[name]
    parts = []
    for start, end in year_chunks(config.FORECAST_START_DATE, config.END_DATE):
        params = {"latitude": lat, "longitude": lon, "start_date": start, "end_date": end,
                  "hourly": ",".join(v + suffix(lead) for v in VARIABLES),
                  "wind_speed_unit": "ms", "timezone": "UTC"}
        if model != "best_match":
            params["models"] = model
        parts.append(request_open_meteo(config.OPEN_METEO_PREVIOUS_RUNS_URL, params,
                                        f"forecasts {model} {lead} {name} {start[:4]}"))
    data = merge_chunks(parts)
    path.write_text(json.dumps(data))
    return data


def build_forecast_hourly(model=config.FORECAST_MODEL, lead=config.FORECAST_LEAD):
    frames = {}
    for name in POINTS:
        data = download_point(name, model, lead)
        # with a named model Open-Meteo adds the model name to each variable, e.g. "..._previous_day1_ecmwf_ifs025"
        if model != "best_match":
            data = {"hourly": {k.replace(f"_{model}", ""): v for k, v in data["hourly"].items()}}
        frames[name] = point_to_frame(data, suffix=suffix(lead))
    return build_indices(frames)


def processed_file(model=config.FORECAST_MODEL, lead=config.FORECAST_LEAD):
    tag = "" if lead == "previous_day1" else f"{lead}_"
    return config.DATA_PROCESSED / f"weather_forecast_{model}_{tag}hourly.csv"
