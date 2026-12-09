# Live forecasts

Every morning, before the day-ahead auction closes at 12:00 Berlin time, a GitHub Actions job forecasts the next day's 24 hourly prices for Germany-Luxembourg with the project's model and commits the forecast here. The commit time proves that the forecast was made before the prices were known; forecasts are never changed afterwards. Each later run scores them against the actual prices.

No delivery day has been scored yet.

## Latest forecast: 2026-12-11

Mean 191.8 €/MWh; cheapest hour 01:00 (145.3 €/MWh), most expensive 19:00 (229.2 €/MWh). File: [`forecasts/2026-12-11.csv`](forecasts/2026-12-11.csv).

Method: see the main [README](../README.md), section 3. Data: Energy-Charts.info (Fraunhofer ISE), Bundesnetzagentur | SMARD.de, Open-Meteo.com (ECMWF IFS); CC BY 4.0.
