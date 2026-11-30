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

# Open-Meteo Previous Runs API: archived weather FORECASTS at a fixed lead time.
# "_previous_day1" = the value forecast 24 hours before the valid time. The day-ahead auction closes at
# 12:00 the day before delivery, so a trader then sees forecasts 12 to 36 hours ahead; 24 hours is the middle.
# Most models are archived from January 2024, so forecast-based work covers 2024 onwards.
OPEN_METEO_PREVIOUS_RUNS_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
FORECAST_START_DATE = "2024-01-01"
FORECAST_LEAD = "previous_day1"
# Which weather model's forecasts to use. "best_match" lets Open-Meteo combine models, and that mix changed in
# early 2025 (day-ahead temperature jumped by about +1 deg C against ERA5 from one quarter to the next).
# One fixed model keeps the inputs consistent between training and test periods: ECMWF IFS 0.25 deg,
# archived from March 2024, no such jump (temperature bias about +-0.3 deg C every quarter).
FORECAST_MODEL = "ecmwf_ifs025"

# Price forecasting (phase 3): walk-forward test months. Training always uses only earlier months;
# the first test month leaves about ten months of forecast-era data for the first training set.
PRICE_TEST_START = "2025-01"
# Probabilistic forecasts: 80 % intervals, calibrated with the model's errors in the previous 3 months
# (so the walk-forward starts 3 months before PRICE_TEST_START)
INTERVAL_ALPHA = 0.2
CALIBRATION_MONTHS = 3

# Battery trading (phase 4). Assumptions for a typical grid-scale lithium-ion battery; all are changeable here.
BATTERY_POWER_MW = 1.0              # maximum charge or discharge rate
BATTERY_ENERGY_MWH = 2.0            # usable storage (a "2-hour" battery)
BATTERY_ROUND_TRIP_EFFICIENCY = 0.88  # share of the charged energy that comes back out
BATTERY_COST_EUR_PER_MWH = 10.0     # wear cost per MWh discharged (degradation), so tiny spreads are not traded

# Live forecast (GitHub Actions, every morning before the auction closes at 12:00 Berlin time)
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
LIVE_DIR = ROOT / "live"
LIVE_START_DATE = "2026-11-01"      # data after the published table, downloaded fresh on every run
