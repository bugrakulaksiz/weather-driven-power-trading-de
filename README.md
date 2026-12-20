# Weather-Driven Power Trading: Germany

*Turning weather forecasts into German power price forecasts, and price forecasts into euros.*

[![tests](https://github.com/bugrakulaksiz/weather-driven-power-trading-de/actions/workflows/tests.yml/badge.svg)](https://github.com/bugrakulaksiz/weather-driven-power-trading-de/actions/workflows/tests.yml)
[![live forecast](https://github.com/bugrakulaksiz/weather-driven-power-trading-de/actions/workflows/live_forecast.yml/badge.svg)](https://github.com/bugrakulaksiz/weather-driven-power-trading-de/actions/workflows/live_forecast.yml)
[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/bugrakulaksiz/weather-driven-power-trading-de/blob/main/notebooks/walkthrough.ipynb)

**[Report (PDF)](report/report.pdf) · [Live track record](live/README.md) · [Run it in Colab](https://colab.research.google.com/github/bugrakulaksiz/weather-driven-power-trading-de/blob/main/notebooks/walkthrough.ipynb) · [How it works](#1-data)**

<!-- LIVE-START -->
> **Live track record: 3 days since 2026-12-19.** Before each day's auction closes, the model forecasts that day's prices and commits the forecast with a time stamp. So far: mean absolute error **41.1 €/MWh** against 33.3 for the naive benchmark (**-24 % lower**); the actual price fell inside the 80 % range in 100 % of hours. Updated daily, last delivery day scored: 2026-12-21 ([details and chart](live/README.md)).
<!-- LIVE-END -->

**In one paragraph.** Using only what is known before the day-ahead auction closes (a weather forecast made 48 hours
ahead, recent prices and the calendar), the model forecasts tomorrow's hourly German power prices **29 % more
accurately** than the standard naive benchmark, tested walk-forward over 22 months. A 1 MW / 2 MWh battery trading on
these forecasts earns **92 % of the perfect-foresight profit**, about **€5,500 per MW per year more** than with
yesterday's prices, and most of the extra comes on days when the wind changes.

![Battery profit by strategy](figures/fig15_battery_profit_by_strategy.png)

Author: Buğra Kulaksız, BSc Climate Science and Meteorological Engineering, Samsun University (2027)

## Results at a glance

1. **The weather explains renewable output, and the forecast already knows it the day before.** An ERA5 wind index
   correlates 0.89–0.93 with German wind generation in every year 2019–2026 (solar: 0.98); the forecast made a day
   ahead does almost as well (0.88).
2. **Gas sets the price level; wind and solar push it down.** From 2019 to 2026 the mean price rose by 76 €/MWh:
   higher fuel costs added 97, more wind and solar took away 21. The cost of gas-fired power, read from power prices
   alone, doubled during 2026 (102 → 220 €/MWh) as the gas price rose.
3. **Solar is cannibalising its own value.** Solar earned 93 % of the average price in 2019 and 52 % in 2025, when a
   quarter of its output was sold at negative prices; 92 % of negative-price hours now fall around midday.
4. **Calm winter days are expensive, and predictable.** Winter days with less than 4 m/s of wind traded at 1.44 times
   their monthly median; the day-ahead forecast flagged 31 of 32 such "Dunkelflaute" days in the last two winters.
5. **A forecast that uses only what is known before the auction beats the naive benchmark by 29 %** (MAE 20.6 vs
   29.1 €/MWh, 22 months walk-forward), and its calibrated 80 % ranges are a third narrower than a naive range at
   the same reliability.
6. **In euros:** a 1 MW / 2 MWh battery planning with the forecast earns 92 % of the perfect-foresight profit, about
   5.5 k€ per year more than planning with yesterday's prices (9.5 k€ for a 4-hour battery). The extra comes mostly
   on days when the wind changes.

## Try it

- **Read:** the [project report](report/report.pdf) (PDF, 7 pages) summarises the methods and results.
- **In the browser:** the Colab notebook reproduces the main results in about five minutes (button above).
- **Live:** the model forecasts each day's prices before the auction closes; the forecasts are committed with a time stamp and scored against the actual prices in [`live/`](live/README.md).
- **On your computer:** the hourly table is published in [`data/published/`](data/published/), so the analysis runs
  without the slow downloads: `python scripts/00_use_published_data.py`, then the steps 05–12 (see
  [How to run the project](#how-to-run-the-project)).
- Every push runs the 37 automated tests on GitHub Actions; they check, among other things, that no forecast uses
  information from the future and that the battery never breaks its physical limits.

## 1. Data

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
| 2026 (Jan–Oct) | 114.0 | 474 |

> [!NOTE]
> **Meteorologist's note: measuring the weather where the power is made.** The wind index uses wind speed at 100 m,
> the hub height of modern turbines, not the usual 10 m station wind, which is slowed down by the ground. Timing
> matters too: Open-Meteo reports solar radiation as the mean of the previous hour, while power data are labelled at
> the start of the hour, so radiation is shifted back by one hour. Without that shift the sun would seem to peak an
> hour too late.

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
under it. The project therefore uses one fixed model, ECMWF IFS 0.25° (temperature bias about ±0.3 °C in every
quarter, wind index error 0.4 m/s), at the cost of starting in March 2024 instead of February.

> [!NOTE]
> **Meteorologist's note: two traps when judging a weather forecast.** First, ERA5 is produced with ECMWF's own
> model, so an ECMWF forecast looks better against ERA5 than an independent model would (a family resemblance); the
> fair test is against something measured, here the actual wind and solar generation. Second, a bias that jumps
> suddenly and then stays, without following the seasons, is the signature of a change in the forecasting system,
> not in the weather.

## 2. Market analysis: how the price is formed

`scripts/05_merit_order.py`

**The merit order holds every year, but its height moves with fuel costs.** The price rises with residual load in every
year. In 2019, going from 20 to 60 GW of residual load raised the price from about 25 to 60 €/MWh; in 2022 the same
step raised it from about 140 to 400 €/MWh.

![Merit order by year](figures/fig01_merit_order_by_year.png)

**What gas-fired power costs can be read from power prices alone.** In hours with 35–45 GW of residual load, gas plants
usually set the price, so the monthly median price in those hours tracks fuel and CO2 costs with the weather held
roughly fixed. It was about 40 €/MWh in 2019, peaked at 491 €/MWh in August 2022, settled at 100–120 €/MWh in
2024–2025 and then doubled during 2026, from 102 €/MWh in February to 220 €/MWh in October. That matches the European
gas price, which rose from about €28/MWh in January 2026 to near €96/MWh in late October after the closure of the
Strait of Hormuz cut Europe off from Qatari LNG ([Euronews, 29 Oct 2026](https://www.euronews.com/2026/10/29/european-natural-gas-prices-soar-what-it-means-for-your-winter-bills)).

![Implied cost of gas-fired power](figures/fig02_implied_gas_power_cost.png)

**Year-to-year price changes come from costs, not from the weather.** The change in the mean price between two years
splits exactly into a *curve shift* (the same residual load became more or less expensive: fuel and CO2 prices, plant
fleet, neighbouring markets) and a *residual-load mix* effect (weather, demand, more wind and solar). Comparing
January–October of each year:

- 2021→2022: +163.5 €/MWh, of which +171.2 curve shift and −7.7 residual-load mix.
- 2025→2026: +26.3 €/MWh, of which +36.8 curve shift and −10.5 residual-load mix.
- 2019→2026: +76.1 €/MWh. More wind and solar pulled the mean price down by 21.4 €/MWh, but higher costs pushed it
  up by 97.4 €/MWh.

![Price change decomposition](figures/fig03_price_change_decomposition.png)

**Negative prices became a solar-noon event.** Negative-price hours rose from 211 (2019) to 576 (2025) and 474 in
January–October 2026. In 2019 only 36 % of them fell between 10:00 and 17:00 local time (many were windy nights); in
2026, 92 %. In negative-price hours of 2026, solar averaged 36.9 GW (other hours 9.3 GW), Germany exported 9.6 GW, and
pumped storage absorbed 5.0 GW, yet 2.7 GW of lignite kept running.

![Negative prices by hour](figures/fig04_negative_prices_by_hour.png)

**Solar earns less and less of the average price (cannibalisation).** The capture rate, the generation-weighted price
a technology earned as a share of the year's mean price, fell for solar from 93 % (2019) to 52 % (2025) and 54 %
(January–October 2026); in 2025 a quarter of all solar output (24 %) was produced at negative prices. Wind stayed at
83–89 % in every year except 2022.

![Capture rates](figures/fig05_capture_rates.png)

**In 2026 even surplus hours became more expensive with gas.** In hours with less than 10 GW of residual load, the
mean price used to hover around zero. From June 2026 it rose to 25–46 €/MWh as the implied cost of gas-fired power
climbed (monthly correlation 0.59 since 2023), and the share of those hours with a negative price fell. One
explanation consistent with the data: exports and storage value cheap midday power at the price it can be sold for
later or abroad, and that price is set by gas. Checking this needs neighbouring prices and storage data (not yet in the
project).

![Low residual load price vs gas](figures/fig06_low_residual_price_vs_gas.png)

**Dunkelflaute: calm winter days are expensive, and the forecast sees them coming** (`scripts/07_dunkelflaute.py`).
Events are defined from the weather, not from generation, so the definition does not depend on installed capacity:
November–February days whose mean 100 m wind speed at the 15 wind points (ERA5) is below 5 m/s, at least two days in
a row. 2019–2026 had 23 such events (55 days).

- The calmer the winter day, the higher the price relative to the surrounding 31 days: 1.44 times the median below
  4 m/s, 0.52 times above 12 m/s.
- The strongest event: on 11–12 December 2024 wind output fell below 3 GW for most of two days, and the price reached
  936 €/MWh at 17:00 on 12 December, the highest hourly price in the data set.
- Up to 2022, Germany was roughly balanced or exporting during these events; in the events of winter 2024/25 it
  imported 5–13 GW on average.
- In the two winters with archived forecasts (November–February 2024/25 and 2025/26), the ECMWF forecast made 24 hours
  ahead flagged 31 of the 32 calm days, with 2 false alarms (probability of detection 0.97, false alarm ratio 0.06).
  The sample is small, and ERA5 and the ECMWF forecast come from the same modelling system, so this is an upper bound
  on real-world skill.

> [!NOTE]
> **Meteorologist's note: why calm and dark come together in winter.** A Dunkelflaute is typically caused by a
> slow-moving high-pressure system. The weak pressure gradient means little wind, and fog or low cloud trapped under the
> temperature inversion blocks the already weak winter sun, often for several days. Such large, slow patterns are
> among the easier situations for weather models, which helps explain why the forecast flagged 31 of 32 calm days.

![Dunkelflaute December 2024](figures/fig07_dunkelflaute_december_2024.png)
![Price by winter wind](figures/fig08_price_by_winter_wind.png)

## 3. Forecasting tomorrow's prices

`scripts/08_price_forecast.py`, `scripts/09_forecast_errors.py`, `scripts/10_price_intervals.py`

**Setup.** The day-ahead auction for day D closes at 12:00 on D-1, so every forecast may only use what is known then:
prices up to D-1, actual load and generation up to D-2, a weather forecast for D and the calendar (incl. German public
holidays). The main model uses the weather forecast made 48 hours before each hour, which was made on D-2 and was
therefore certainly available at gate closure. A test checks that changing prices on day D and later leaves the
features of day D unchanged. The model is a gradient-boosting regressor that learns the deviation of the hourly price
from the mean of the last 7 days, so that it can follow fuel price moves it has not seen in training. It is tested
walk-forward: each month of January 2025 – October 2026 is forecast by a model trained only on earlier months
(training data start in March 2024, when the forecast archive starts).

| Forecast (16,056 hours) | MAE (€/MWh) | RMSE (€/MWh) |
|---|---|---|
| Same hour yesterday (best naive benchmark) | 29.1 | 45.5 |
| Same hour last week | 37.1 | 56.6 |
| Model without weather | 28.3 | 41.2 |
| **Model with weather forecast made 48 h ahead** | **20.6** | **30.9** |
| Model with forecast made 24 h ahead (partly after gate closure: optimistic) | 20.3 | 30.8 |
| Model with the weather that actually happened (ERA5, not possible in practice) | 20.3 | 30.4 |

- Weather is what makes the model work: without it, the model is barely better than "same hour yesterday"; with the
  weather forecast its error is 29 % lower. It beats the naive forecast in 21 of 22 months.
- Using the realistic 48-hour forecast instead of the 24-hour one costs only about 0.3 €/MWh, and perfect knowledge
  of the weather at the 15 points would help no more than that. The remaining error comes from what 15 points and an
  hourly index cannot capture, and from the market itself.
- How precise are these numbers? Before all inputs were rounded to 4 decimals, the same code gave results up to
  0.3 €/MWh apart on two computers, because tiny floating-point differences move the model's split points.
  Differences between model versions of that size should be read as noise.
- **Where it goes wrong.** The model gains most in the daytime and early evening, when wind and solar set the price
  (07:00–21:00: 9–15 €/MWh better than the naive forecast; at night 2–5). It is too cautious at the
  extremes: in the 5 % most expensive hours it was on average 34.2 €/MWh too low, in negative-price hours 15.1 €/MWh
  too high. The worst days are price spikes and the day after them (20–21 January 2025: −101.5 and then +90.8 €/MWh
  on average), because the spike enters the next day's inputs as "yesterday's price". February 2025, the one month in
  which the naive forecast was better, followed the extreme Dunkelflaute spikes of November and December 2024: the
  model expected calm days to be far more expensive than they turned out to be.
- These extremes are where a trader makes or loses money, which is why the model also forecasts ranges, not only
  single values.

> [!NOTE]
> **Meteorologist's note: why the same wind error costs different amounts.** A turbine's output rises roughly with
> the cube of the wind speed between about 3 m/s (cut-in) and about 12 m/s (rated power), and stays flat above. A 1
> m/s forecast error therefore matters a lot at 7 m/s and hardly at all at 15 m/s. A gradient-boosting model can
> learn this curved relationship; a straight-line model could not.

**Forecasting a range instead of one number.** For every hour, three gradient-boosting models forecast the 10 %, 50 %
and 90 % quantiles of the price (the 80 % range and the median), walk-forward like the point forecast. The raw ranges
were far too narrow: the actual price fell inside them in only 54.8 % of hours instead of 80 %. They are therefore
calibrated month by month with the model's own out-of-sample misses in the previous three months, separately below
and above the range (split conformal prediction; it uses only past errors, so it could run in real time). Windows of
one to three months were tried and gave 75.7–78.0 % coverage; three months is used.

| 80 % ranges, Jan 2025 – Oct 2026 | Hours inside | Mean width (€/MWh) | Interval score (lower is better) |
|---|---|---|---|
| Naive: same hour yesterday ± its own recent errors | 78.9 % | 90.7 | 170.4 |
| Model, raw quantiles | 54.8 % | 39.0 | 109.5 |
| **Model, calibrated** | **78.0 %** | **61.3** | **98.6** |

- At almost the same reliability as the naive range, the model's range is a third narrower (61.3 vs 90.7 €/MWh).
  The interval score, which rewards narrow ranges and penalises misses, is 42 % lower.
- The median forecast is itself slightly better than the point forecast (MAE 19.8 vs 20.6 €/MWh): it is less pulled
  by the rare spikes.
- **The range knows about the weather.** In winter, on days with a forecast daily mean wind below 5 m/s (Dunkelflaute
  risk), the range is 99.3 €/MWh wide on average, against 55–66 €/MWh on windier winter days.
- The calibration only learns from the past, so it lags sudden changes: in March 2026 and in September–October 2026,
  when gas prices rose quickly, only 48–62 % of hours fell inside the range.

![Forecast range week](figures/fig13_forecast_range_week.png)
![Range coverage by month](figures/fig14_range_coverage_by_month.png)

![Forecast error by model](figures/fig09_forecast_error_by_model.png)
![Forecast error by month](figures/fig10_forecast_error_by_month.png)
![Forecast error by hour](figures/fig11_forecast_error_by_hour.png)
![Typical forecast week](figures/fig12_typical_forecast_week.png)

## 4. Battery trading: what the forecast is worth in euros

`scripts/11_battery_trading.py`, `scripts/12_battery_risk_and_sensitivity.py`

**Setup.** A 1 MW / 2 MWh battery (round-trip efficiency 88 %, wear cost 10 €/MWh discharged; all in
`src/wdpt/config.py`) trades in the day-ahead auction. Every day it plans when to charge and discharge from a price
forecast made the day before, by solving a small mixed-integer optimisation (never charging and discharging in the
same hour, empty at the start and end of each day), and is then paid the actual prices. Tests check the physical
limits and that no plan beats perfect foresight.

| Strategy (plan based on …) | Profit Nov 2025 – Oct 2026 | Profit 2025 | Share of perfect foresight (Jan 2025 – Oct 2026) | Loss-making days |
|---|---|---|---|---|
| Actual prices (perfect foresight, impossible) | 89.4 k€ | 77.5 k€ | 100 % | 0 % |
| **The model's forecast** | **82.0 k€** | **70.6 k€** | **92 %** | 2.2 % |
| Yesterday's prices | 76.4 k€ | 64.3 k€ | 85 % | 4.2 % |
| A fixed clock rule (charge 12–14 h, discharge 18–20 h) | 52.9 k€ | 42.0 k€ | 59 % | 11.5 % |

- The forecast is worth about **5,500–6,300 € per MW per year** more than planning with yesterday's prices
  (+7 % in the last 12 months, +10 % in 2025), and it halves the number of loss-making days.
- Yesterday's prices already earn 85 % of the maximum, because the daily price shape (cheap at noon, expensive in
  the evening) repeats. The forecast earns its extra money when the weather changes: on days when daily wind
  generation changed by more than 10 GW from the day before, it earned 24.7 € more per day than yesterday's prices;
  on days with a change below 5 GW, 10–12 € more.
- Simplifications: hourly prices (the auction has been quarter-hourly since October 2025), no influence of the
  battery on prices, day-ahead market only (no intraday or balancing markets), no investment costs.

> [!NOTE]
> **Meteorologist's note: persistence.** "Yesterday's prices" is the market version of the oldest benchmark in
> weather forecasting, persistence: tomorrow will be like today. Persistence is hard to beat while the weather stays
> the same and fails when a front passes, and that is exactly where the forecast earned its extra money (see the
> figure on forecast value by wind change).

**Using the forecast ranges: cautious planning.** The battery can plan as if buying costs more and selling earns
less than the median forecast, moving towards the ends of the 80 % range (caution 0 = median, 1 = end of the range).

| Caution | Profit Nov 2025 – Oct 2026 | Loss-making days | Worst day | Energy sold per day |
|---|---|---|---|---|
| 0 (median forecast) | 82.5 k€ | 2.2 % | −40 € | 2.85 MWh |
| 0.25 | 81.2 k€ | 0.7 % | −17 € | 2.29 MWh |
| 0.5 | 77.8 k€ | 0.9 % | −17 € | 1.85 MWh |
| 1 | 60.0 k€ | 0 % | 0 € | 1.09 MWh |

- In day-ahead trading the daily downside is small to begin with (the worst day lost 40 €), so the ranges are not
  needed to avoid big losses. What a little caution buys is less wear: at caution 0.25 the battery sells 20 % less
  energy for 1.5 % less profit, which pays off if degradation is more expensive than the assumed 10 €/MWh.

**How much do the results depend on the battery assumptions?** Changing one assumption at a time, the model forecast
always earned 89–94 % of perfect foresight and 2.7–9.5 k€ per year more than yesterday's prices. The extra value
grows with storage duration (1-hour battery 2.7 k€, 4-hour battery 9.5 k€), because a longer battery has more
hours to choose and so profits more from knowing which ones will be cheap and expensive. Efficiency (80–92 %) and
wear cost (0–25 €/MWh) change total profit by −16 % to +12 % but the forecast's extra value hardly at all
(5.3–5.9 k€).

![Battery profit by strategy](figures/fig15_battery_profit_by_strategy.png)
![Forecast value by wind change](figures/fig16_forecast_value_by_wind_change.png)
![Battery example day](figures/fig17_battery_example_day.png)
![Cautious planning](figures/fig18_cautious_battery_planning.png)
![Battery sensitivity](figures/fig19_battery_sensitivity.png)

## Limitations

- **Hourly resolution.** The day-ahead auction has been quarter-hourly since October 2025; the project averages to
  hours.
- **Weather at 15 points.** The wind, solar and temperature indices average 15 representative points, not the whole
  country or the actual turbine and panel locations; part of the remaining forecast error comes from this.
- **Short forecast archive.** Archived forecasts start in March 2024, so forecast-based results rest on about two
  and a half years, with two winters.
- **No fuel price data.** Gas and CO2 prices enter only through recent power prices (the implied cost of gas-fired
  power); a sudden fuel price move is learned with a delay, which also makes the forecast ranges lag (2026).
- **Simplified battery.** Day-ahead market only (no intraday or balancing markets), no influence on prices, empty at
  the start and end of each day, no investment costs.

## Background: the 2024 pilot study

Seven small scripts in [`pilot/`](pilot/) with public hourly data for 2024.

- **Price follows residual load along the merit order** (correlation 0.79). Residual load = load − wind − solar: the demand that coal and gas plants must cover.
- **Weather explains renewable output.** A wind index (mean 100 m ERA5 wind speed at six northern points) correlates 0.91 with German wind generation; a solar index (four southern points) 0.98 with solar generation.
- **Windy days are cheap.** The windiest 20 % of days averaged 55.0 €/MWh, the calmest 20 % 105.6 €/MWh.
- **Negative prices are a solar-noon effect.** 457 hours had negative prices; 77 % of them fell between 10:00 and 17:00 local time, when solar output averaged 23.9 GW (year average 6.8 GW).
- **Weather helps forecast the price.** Trained on January–September and tested on October–December 2024, a gradient-boosting model with weather, calendar and the last 7 days' price level had a mean absolute error of 28.6 €/MWh, 24 % lower than "same hour yesterday" (37.7).

![Price vs residual load](pilot/figures/fig1_price_vs_residual_load.png)
![Calm vs windy days](pilot/figures/fig4_calm_vs_windy_days.png)

All pilot figures: [`pilot/figures/`](pilot/figures/).

## Project phases

| Phase | Content | Status |
|---|---|---|
| 0. Setup + pilot | Repository structure; one-year pilot study (2024) | ✅ Done |
| 1. Data | Prices, generation and load 2019–2026; ERA5 reanalysis (what happened) **and archived day-ahead weather forecasts** (what a trader knew); caching, quality checks, tests | ✅ Done |
| 2. Market analysis | Merit order by year (incl. 2022 gas crisis), negative prices, solar capture price, Dunkelflaute events | ✅ Done |
| 3. Price forecasting | Only information available the day before; naive baselines; gradient boosting; probabilistic (interval) forecasts; walk-forward backtest | ✅ Done |
| 4. Trading | Battery (1 MW / 2 MWh) arbitrage on the forecast vs perfect foresight and a naive rule, in €; cautious planning with the forecast ranges; sensitivity to the battery assumptions | ✅ Done |
| 5. Presentation | Colab notebook, automated tests (GitHub Actions), published data, project report | ✅ Done |

## Data

| What | Source | License |
|---|---|---|
| Day-ahead price (DE-LU), load, generation by type | [Energy-Charts API](https://api.energy-charts.info), Fraunhofer ISE (prices from Bundesnetzagentur / SMARD.de) | CC BY 4.0 |
| Weather reanalysis (ERA5) | [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) | CC BY 4.0 |
| Archived weather forecasts: ECMWF IFS 0.25°, values forecast 24 h and 48 h before each hour, March 2024 onwards | [Open-Meteo Previous Runs API](https://open-meteo.com/en/docs/previous-runs-api) | CC BY 4.0 |

## Repository structure

```
pilot/            one-year pilot study (2024)
src/wdpt/         project code (package)
scripts/          the steps of the project, run in order (00 = start from the published data)
notebooks/        Colab walkthrough
report/           project report (PDF)
tests/            automated tests (run on every push by .github/workflows/tests.yml)
live/             daily live forecasts and their track record (.github/workflows/live_forecast.yml)
figures/          figures of the full project
data/published/   compressed hourly table (the downloaded and processed data are not stored)
```

## How to run the project

```bash
python -m venv .venv
.venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install -e .              # installs the project package (src/wdpt)
python scripts/00_use_published_data.py   # shortcut: unpack the published table and skip steps 01-04
python scripts/01_download_energy.py
python scripts/02_download_weather_era5.py
python scripts/03_download_weather_forecasts.py
python scripts/03_download_weather_forecasts.py --lead previous_day2   # forecasts made 48 h ahead (main model)
python scripts/04_build_dataset.py      # joins everything and runs the data quality checks
python scripts/05_merit_order.py        # phase 2: merit order, implied gas power cost, price change decomposition
python scripts/06_negative_prices_and_capture.py   # phase 2: negative prices, capture prices, low residual load
python scripts/07_dunkelflaute.py       # phase 2: Dunkelflaute events and forecast detection
python scripts/08_price_forecast.py     # phase 3: walk-forward price forecasts vs naive benchmarks (2-3 min)
python scripts/09_forecast_errors.py    # phase 3: where and when the forecast goes wrong
python scripts/10_price_intervals.py    # phase 3: 80 % forecast ranges, calibrated (about 3 min)
python scripts/11_battery_trading.py    # phase 4: battery trading on the forecasts, in €
python scripts/12_battery_risk_and_sensitivity.py   # phase 4: cautious planning, sensitivity (about 3 min)
python -m pytest              # automated checks
update                        # Windows: get the latest version from GitHub (resets re-created figures, then git pull)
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
Code: MIT License (see `LICENSE`). Data attribution: Energy-Charts.info (Fraunhofer ISE), Bundesnetzagentur | SMARD.de, Open-Meteo.com (ERA5, Copernicus Climate Change Service).
