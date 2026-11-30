# Weather-Driven Power Trading: Germany

**How much of the German electricity price does the weather explain, and can a trader turn day-ahead weather forecasts into money?**

The project follows one chain from start to finish:

**weather forecast → wind and solar generation → residual load → price forecast → battery trading decision → result in €**

Author: Buğra Kulaksız, BSc Climate Science and Meteorological Engineering, Samsun University (2027)

> **Status:** work in progress. The pilot and phase 1 (data) are finished; the project is being built phase by phase.

## Roadmap

| Phase | Content | Status |
|---|---|---|
| 0. Setup + pilot | Repository structure; one-year pilot study (2024) | ✅ Done |
| 1. Data | Prices, generation and load 2019–2026; ERA5 reanalysis (what happened) **and archived day-ahead weather forecasts** (what a trader knew); caching, quality checks, tests | ✅ Done |
| 2. Market analysis | Merit order by year (incl. 2022 gas crisis), negative prices, solar capture price, Dunkelflaute events | Planned |
| 3. Price forecasting | Only information available the day before; naive baselines; gradient boosting; probabilistic (interval) forecasts; walk-forward backtest | Planned |
| 4. Trading | Battery (1 MW / 2 MWh) arbitrage on the forecast vs perfect foresight and a naive rule, in € | Planned |
| 5. Presentation | Colab notebook, automated tests (GitHub Actions), final report | Planned |

## Pilot study: Germany 2024

Seven small scripts in [`pilot/`](pilot/) with public hourly data for 2024.

- **Price follows residual load along the merit order** (correlation 0.79). Residual load = load − wind − solar: the demand that coal and gas plants must cover.
- **Weather explains renewable output.** A wind index (mean 100 m ERA5 wind speed at six northern points) correlates 0.91 with German wind generation; a solar index (four southern points) 0.98 with solar generation.
- **Windy days are cheap.** The windiest 20 % of days averaged 55.0 €/MWh, the calmest 20 % 105.6 €/MWh.
- **Negative prices are a solar-noon effect.** 457 hours had negative prices; 77 % of them fell between 10:00 and 17:00 local time, when solar output averaged 23.9 GW (year average 6.8 GW).
- **Weather helps forecast the price.** Trained on January–September and tested on October–December 2024, a gradient-boosting model with weather, calendar and the last 7 days' price level had a mean absolute error of 28.6 €/MWh, 24 % lower than "same hour yesterday" (37.7).

![Price vs residual load](pilot/figures/fig1_price_vs_residual_load.png)
![Calm vs windy days](pilot/figures/fig4_calm_vs_windy_days.png)

All pilot figures: [`pilot/figures/`](pilot/figures/).

## Phase 1 results: the data

One hourly table, 1 January 2019 to 31 October 2026 (68,664 hours, German local time), with three kinds of columns:
market data (`price_eur_mwh`, `*_gw`), the weather that actually happened (`*_era5`) and the day-ahead weather
forecast a trader saw before the auction (`*_fc`).

**Data quality** (`scripts/04_build_dataset.py`): no missing or duplicate hours; no missing prices, load or generation;
time kept in UTC, so every year has exactly one 23-hour and one 25-hour day (daylight saving time); no values outside
plausibility bounds; no solar generation in darkness. The forecast archive starts later (see below).

**The market changed a lot in eight years.**

| Year | Mean day-ahead price (€/MWh) | Hours with negative price |
|---|---|---|
| 2019 | 37.7 | 211 |
| 2020 | 30.5 | 298 |
| 2021 | 96.8 | 139 |
| 2022 | 235.4 | 69 |
| 2023 | 95.2 | 301 |
| 2024 | 78.5 | 457 |
| 2025 | 89.3 | 576 |
| 2026 (Jan–Oct) | 114.0 | 475 |

**Weather explains renewable output, every year.** Correlation of the ERA5 wind index with German wind generation:
0.89–0.93 in each year 2019–2026; solar index with solar generation: 0.98 in each year.

**A trader already has most of this information the day before.** Using the forecast made 24 hours ahead instead of
the weather that actually happened barely changes the picture (2024–2026):

| | Weather that happened (ERA5) | Day-ahead forecast |
|---|---|---|
| Wind index vs wind generation | 0.89 | 0.88 |
| Solar index vs solar generation | 0.98 | 0.98 |

**Choosing the forecast model.** Open-Meteo's default ("best match") combines several weather models. Its day-ahead
temperature was close to ERA5 until early 2025 and then about 1 °C warmer in every quarter: a change in the models
behind it, not in the weather. A price model trained on 2024 and tested on 2025–2026 would see inputs that had shifted
under it. The project therefore uses one fixed model, ECMWF IFS 0.25° (temperature bias within ±0.3 °C in every
quarter, wind index error 0.4 m/s), at the cost of starting in March 2024 instead of February.

## Data

| What | Source | License |
|---|---|---|
| Day-ahead price (DE-LU), load, generation by type | [Energy-Charts API](https://api.energy-charts.info), Fraunhofer ISE (prices from Bundesnetzagentur / SMARD.de) | CC BY 4.0 |
| Weather reanalysis (ERA5) | [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) | CC BY 4.0 |
| Archived day-ahead weather forecasts: ECMWF IFS 0.25°, value forecast 24 h before each hour, March 2024 onwards | [Open-Meteo Previous Runs API](https://open-meteo.com/en/docs/previous-runs-api) | CC BY 4.0 |

## Repository structure

```
pilot/       one-year pilot study (finished)
src/wdpt/    project code (package), built phase by phase
scripts/     the steps of the project, run in order
notebooks/   analysis notebooks
tests/       automated tests
figures/     figures of the full project
```

## How to run the project

```bash
python -m venv .venv
.venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install -e .              # installs the project package (src/wdpt)
python scripts/01_download_energy.py
python scripts/02_download_weather_era5.py
python scripts/03_download_weather_forecasts.py
python scripts/04_build_dataset.py      # joins everything and runs the data quality checks
python -m pytest              # automated checks
```

## How to run the pilot

```bash
python -m venv .venv
.venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cd pilot
python step2_prices.py        # then step3 ... step8 in order
```

Code: MIT License (see `LICENSE`). Data attribution: Energy-Charts.info (Fraunhofer ISE), Bundesnetzagentur | SMARD.de, Open-Meteo.com (ERA5, Copernicus Climate Change Service).
