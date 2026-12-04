# Live forecasts

Every morning, before the day-ahead auction closes at 12:00 Berlin time, a GitHub Actions job forecasts the next day's 24 hourly prices for Germany-Luxembourg with the project's model and commits the forecast here. The commit time proves that the forecast was made before the prices were known; forecasts are never changed afterwards. Each later run scores them against the actual prices.

No delivery day has been scored yet.

Method: see the main [README](../README.md), section 3. Data: Energy-Charts.info (Fraunhofer ISE), Bundesnetzagentur | SMARD.de, Open-Meteo.com (ECMWF IFS); CC BY 4.0.
