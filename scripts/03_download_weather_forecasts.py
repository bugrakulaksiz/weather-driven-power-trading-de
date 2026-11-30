"""Phase 1, step 3: archived day-ahead weather forecasts for the 15 points, averaged into the same indices as ERA5.

Run from the project folder:  python scripts/03_download_weather_forecasts.py
Needs the outputs of steps 1 and 2 for the comparison. The first run takes about 7 minutes; later runs use the cache.
"""
import pandas as pd

from wdpt import config, forecasts


def main():
    print(f"Open-Meteo Previous Runs ({config.FORECAST_LEAD}): 15 points, "
          f"{config.FORECAST_START_DATE} to {config.END_DATE}")
    fc = forecasts.build_forecast_hourly()
    out = config.DATA_PROCESSED / "weather_forecast_hourly.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    fc.to_csv(out)
    print(f"\nSaved {len(fc):,} hours to {out.relative_to(config.ROOT)}")

    year = fc.index.tz_convert(config.LOCAL_TZ).year.rename("year")
    coverage = fc.notna().groupby(year).mean().mul(100)
    print("\nCoverage: % of hours with a forecast value")
    print(coverage[["wind_index", "solar_index", "temp_index"]].round(1).to_string())
    first = {c: fc[c].first_valid_index() for c in ["wind_index", "solar_index", "temp_index"]}
    print("First hour with data:", {c: str(t) for c, t in first.items()})

    era5_file = config.DATA_PROCESSED / "weather_era5_hourly.csv"
    power_file = config.DATA_PROCESSED / "power_hourly.csv"
    if not (era5_file.exists() and power_file.exists()):
        print("Run steps 1 and 2 first to compare forecasts with ERA5 and generation.")
        return
    era5 = pd.read_csv(era5_file, index_col="time_utc", parse_dates=True)
    power = pd.read_csv(power_file, index_col="time_utc", parse_dates=True)
    df = (fc.add_suffix("_fc").join(era5, how="inner").join(power[["wind_gw", "solar_gw", "load_gw"]], how="inner")
            .dropna())
    year = df.index.tz_convert(config.LOCAL_TZ).year.rename("year")
    g = df.groupby(year)

    def corr(a, b):
        return g.apply(lambda d: d[a].corr(d[b]))

    check = pd.DataFrame({
        "wind_fc_vs_era5": corr("wind_index_fc", "wind_index"),
        "wind_bias_ms": g.apply(lambda d: (d["wind_index_fc"] - d["wind_index"]).mean()),
        "wind_mae_ms": g.apply(lambda d: (d["wind_index_fc"] - d["wind_index"]).abs().mean()),
        "wind_era5_vs_gen": corr("wind_index", "wind_gw"),
        "wind_fc_vs_gen": corr("wind_index_fc", "wind_gw"),
        "solar_era5_vs_gen": corr("solar_index", "solar_gw"),
        "solar_fc_vs_gen": corr("solar_index_fc", "solar_gw"),
        "temp_mae_c": g.apply(lambda d: (d["temp_index_fc"] - d["temp_index"]).abs().mean()),
    })
    print("\nDay-ahead forecast vs ERA5 (what happened) and vs actual generation:")
    print(check.round(2).to_string())


if __name__ == "__main__":
    main()
