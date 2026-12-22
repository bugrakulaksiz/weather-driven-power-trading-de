# Live forecasts

A GitHub Actions job forecasts the hourly day-ahead prices for Germany-Luxembourg with the project's model, one delivery day at a time, always before that day's auction closes (12:00 Berlin time on the day before), and commits each forecast here. The commit time and the `created_utc` column prove that the forecast was made before the prices were known; forecasts are never changed afterwards. Later runs score them against the actual prices.

## Track record

| Days scored | MAE model (€/MWh) | MAE naive: same hour yesterday | Improvement | Hours inside the 80 % range |
|---|---|---|---|---|
| 5 (from 2026-12-19) | 36.4 | 32.0 | -14 % | 100 % |

![Latest forecasts](latest.png)

## Last 14 days

| Delivery day | Made (UTC) | MAE model | MAE naive | Inside 80 % range | Mean price |
|---|---|---|---|---|---|
| 2026-12-23 | 2026-12-21 21:05 | 20.3 | 42.0 | 100 % | 146.8 |
| 2026-12-22 | 2026-12-20 12:19 | 38.1 | 18.0 | 100 % | 181.1 |
| 2026-12-21 | 2026-12-19 15:02 | 86.1 | 19.7 | 100 % | 197.8 |
| 2026-12-20 | 2026-12-18 12:48 | 18.7 | 50.0 | 100 % | 182.1 |
| 2026-12-19 | 2026-12-17 22:07 | 18.6 | 30.2 | 100 % | 132.1 |

## Latest forecast: 2026-12-24

Mean 65.4 €/MWh; cheapest hour 05:00 (26.5 €/MWh), most expensive 22:00 (127.1 €/MWh). File: [`forecasts/2026-12-24.csv`](forecasts/2026-12-24.csv).

Method: see the main [README](../README.md), section 3. Data: Energy-Charts.info (Fraunhofer ISE), Bundesnetzagentur | SMARD.de, Open-Meteo.com (ECMWF IFS); CC BY 4.0.
