# Pilot study: Germany 2024

A first, one-year version of the project, written as seven small scripts that run in order.
It answered the basic questions and showed that the full project is worth doing.

| Script | What it does |
|---|---|
| `step2_prices.py` | Downloads 2024 day-ahead prices (DE-LU) |
| `step3_generation.py` | Downloads load, wind and solar; computes residual load |
| `step4_first_chart.py` | Joins the data; price vs residual load |
| `step5_weather_one_point.py` | ERA5 weather for one point; first correlations |
| `step6_weather_indices.py` | Wind and solar indices from 10 points |
| `step7_negative_prices_and_wind_days.py` | Negative prices; calm vs windy days |
| `step8_simple_model.py` | Forecast model vs naive baseline |

Run from this folder: `python step2_prices.py`, then step3 … step8. Figures are saved in `figures/`.
