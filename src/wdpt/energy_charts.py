"""Download German day-ahead prices and generation from the Energy-Charts API (Fraunhofer ISE).

Every yearly download is saved to data/raw/energy_charts/ (a cache), so it happens only once.
"""
import json
import time

import pandas as pd
import requests

from . import config

# Energy-Charts series name -> our column name (values in GW after conversion)
POWER_COLUMNS = {
    "Load": "load_gw",
    "Wind onshore": "wind_onshore_gw",
    "Wind offshore": "wind_offshore_gw",
    "Solar": "solar_gw",
    "Fossil gas": "gas_gw",
    "Fossil hard coal": "hard_coal_gw",
    "Fossil brown coal / lignite": "lignite_gw",
    "Nuclear": "nuclear_gw",
    "Biomass": "biomass_gw",
    "Hydro pumped storage": "pumped_storage_gen_gw",
    "Hydro pumped storage consumption": "pumped_storage_use_gw",   # reported as negative; made positive below
    "Cross border electricity trading": "net_import_gw",          # positive = Germany imports, negative = exports
}

_last_call = 0.0


def _get(endpoint, params):
    """One API request, spaced out to respect the rate limit and retried if the API says 'too many requests'."""
    global _last_call
    for attempt in range(5):
        wait = config.SECONDS_BETWEEN_CALLS - (time.time() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.time()
        try:
            response = requests.get(f"{config.ENERGY_CHARTS_URL}/{endpoint}", params=params, timeout=120)
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as error:
            print(f"    no answer from Energy-Charts ({type(error).__name__}), attempt {attempt + 1}/5, "
                  f"waiting 60 s", flush=True)
            time.sleep(60)
            continue
        if response.status_code == 429:
            pause = int(response.headers.get("Retry-After", 60))
            print(f"    rate limit reached, waiting {pause} s", flush=True)
            time.sleep(pause)
            continue
        response.raise_for_status()
        return response.json()
    raise RuntimeError(f"Energy-Charts request failed 5 times: {endpoint} {params}")


def download_year(endpoint, params, year):
    """Return one year of raw data, from the cache if it was downloaded before."""
    path = config.DATA_RAW / "energy_charts" / f"{endpoint}_{year}.json"
    if path.exists():
        return json.loads(path.read_text())
    path.parent.mkdir(parents=True, exist_ok=True)
    start, end = f"{year}-01-01", min(f"{year}-12-31", config.END_DATE)
    print(f"  downloading {endpoint} {start} to {end} ...", flush=True)
    data = _get(endpoint, {**params, "start": start, "end": end})
    path.write_text(json.dumps(data))
    return data


def prices_to_frame(data):
    """Raw price response -> table with a UTC time index."""
    index = pd.to_datetime(data["unix_seconds"], unit="s", utc=True)
    return pd.DataFrame({"price_eur_mwh": data["price"]}, index=index)


def power_to_frame(data):
    """Raw generation response -> table with one column per series (MW), UTC time index."""
    index = pd.to_datetime(data["unix_seconds"], unit="s", utc=True)
    return pd.DataFrame({p["name"]: p["data"] for p in data["production_types"]}, index=index)


def to_hourly(df):
    """Average 15-minute values to hours (prices are quarter-hourly from October 2025)."""
    return df.apply(pd.to_numeric, errors="coerce").resample("1h").mean()


def hourly_from_responses(price_data, power_data):
    """One hourly table from one raw price response and one raw generation response."""
    power = power_to_frame(power_data)
    power = power[[c for c in POWER_COLUMNS if c in power.columns]].rename(columns=POWER_COLUMNS) / 1000
    return to_hourly(prices_to_frame(price_data)).join(to_hourly(power), how="outer")


def finish_table(frames):
    """Join hourly pieces, remove floating-point noise and add the derived columns."""
    df = pd.concat(frames).sort_index()
    df = df[~df.index.duplicated()]
    # Averaging quarter-hours leaves floating-point noise (e.g. -1e-15 instead of 0) that differs between computers
    # and library versions. It can turn a zero price into a "negative" one, and it can move a value across a split
    # point of the forecast model. Rounding to 4 decimals (0.0001 €/MWh, 0.1 MW) removes the noise and loses nothing,
    # so every computer gets exactly the same table and the same model results.
    df = df.round(4)
    df.index.name = "time_utc"
    if "nuclear_gw" in df:
        df["nuclear_gw"] = df["nuclear_gw"].fillna(0)   # last German nuclear plants closed in April 2023
    if "pumped_storage_use_gw" in df:
        df["pumped_storage_use_gw"] = df["pumped_storage_use_gw"].abs()
    df["wind_gw"] = df["wind_onshore_gw"] + df["wind_offshore_gw"]
    df["residual_load_gw"] = df["load_gw"] - df["wind_gw"] - df["solar_gw"]
    return df


def build_hourly(years):
    """Prices and generation for the given years as one hourly table."""
    frames = [hourly_from_responses(download_year("price", {"bzn": config.BIDDING_ZONE}, year),
                                    download_year("public_power", {"country": config.COUNTRY}, year))
              for year in years]
    return finish_table(frames)


def download_range(start, end):
    """Prices and generation for a date range, straight from the API (no cache): used by the live forecast."""
    price = _get("price", {"bzn": config.BIDDING_ZONE, "start": start, "end": end})
    power = _get("public_power", {"country": config.COUNTRY, "start": start, "end": end})
    return finish_table([hourly_from_responses(price, power)])
