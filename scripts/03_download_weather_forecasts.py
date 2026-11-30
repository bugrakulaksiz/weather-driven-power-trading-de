"""Phase 1, step 3: archived day-ahead weather forecasts for the 15 points, averaged into the same indices as ERA5.

Run from the project folder:
    python scripts/03_download_weather_forecasts.py                        # model set in config (FORECAST_MODEL)
    python scripts/03_download_weather_forecasts.py --model ecmwf_ifs025   # one fixed model, for comparison
    python scripts/03_download_weather_forecasts.py --lead previous_day2   # forecasts made 48 hours ahead
Needs the outputs of steps 1 and 2 for the comparison. A first download takes about 15 minutes; later runs use the cache.
"""
import argparse

import pandas as pd

from wdpt import config, dataset, forecasts, quality


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=config.FORECAST_MODEL)
    parser.add_argument("--lead", default=config.FORECAST_LEAD, choices=["previous_day1", "previous_day2"])
    args = parser.parse_args()
    model, lead = args.model, args.lead

    print(f"Open-Meteo Previous Runs ({lead}, model {model}): 15 points, "
          f"{config.FORECAST_START_DATE} to {config.END_DATE}")
    fc = forecasts.build_forecast_hourly(model, lead)
    out = forecasts.processed_file(model, lead)
    out.parent.mkdir(parents=True, exist_ok=True)
    fc.to_csv(out)
    print(f"\nSaved {len(fc):,} hours to {out.relative_to(config.ROOT)}")

    year = fc.index.tz_convert(config.LOCAL_TZ).year.rename("year")
    coverage = fc.notna().groupby(year).mean().mul(100)
    print("\nCoverage: % of hours with a forecast value")
    print(coverage[["wind_index", "solar_index", "temp_index"]].round(1).to_string())
    first = {c: str(fc[c].first_valid_index()) for c in ["wind_index", "solar_index", "temp_index"]}
    print("First hour with data:", first)

    try:
        power = dataset.read_processed("power_hourly.csv")
        era5 = dataset.read_processed("weather_era5_hourly.csv")
    except FileNotFoundError:
        print("Run steps 1 and 2 first to compare forecasts with ERA5 and generation.")
        return
    df = dataset.join_sources(power, era5, fc).dropna(subset=["wind_index_fc", "temp_index_fc"])
    g = df.groupby("year_local")

    def corr(a, b):
        return g.apply(lambda d: d[a].corr(d[b]))

    check = pd.DataFrame({
        "wind_fc_vs_era5": corr("wind_index_fc", "wind_index_era5"),
        "wind_era5_vs_gen": corr("wind_index_era5", "wind_gw"),
        "wind_fc_vs_gen": corr("wind_index_fc", "wind_gw"),
        "solar_era5_vs_gen": corr("solar_index_era5", "solar_gw"),
        "solar_fc_vs_gen": corr("solar_index_fc", "solar_gw"),
    })
    print("\nDay-ahead forecast vs ERA5 (what happened) and vs actual generation:")
    print(check.round(3).to_string())

    monthly = quality.forecast_error_by_month(df)
    quarter = pd.Index(pd.PeriodIndex(monthly.index, freq="M").asfreq("Q").astype(str))
    cols = ["wind_index_onshore_bias", "wind_index_offshore_bias", "wind_index_mae", "temp_index_bias", "temp_index_mae"]
    print("\nForecast minus ERA5 by quarter (a sudden jump suggests a change of forecast model):")
    print(monthly[cols].groupby(quarter.rename("quarter")).mean().round(2).to_string())


if __name__ == "__main__":
    main()
