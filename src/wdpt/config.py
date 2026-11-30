"""All project settings in one place."""
from pathlib import Path

# Folders
ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
FIGURES = ROOT / "figures"

# Study period. Germany and Luxembourg have formed one price zone (DE-LU) since October 2018,
# so 2019 is the first full year with one consistent price series.
START_YEAR = 2019
END_DATE = "2026-10-31"          # last complete month when phase 1 started

# Market
BIDDING_ZONE = "DE-LU"
COUNTRY = "de"
LOCAL_TZ = "Europe/Berlin"

# Energy-Charts API (Fraunhofer ISE): free, no key, but at most about 2 requests per minute
ENERGY_CHARTS_URL = "https://api.energy-charts.info"
SECONDS_BETWEEN_CALLS = 35

# Open-Meteo Historical Weather API (ECMWF ERA5 reanalysis): free, no key
OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
SECONDS_BETWEEN_WEATHER_CALLS = 25
