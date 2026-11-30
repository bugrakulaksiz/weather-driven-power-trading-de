"""Phase 1, step 2: ERA5 weather for 15 points (2019 to END_DATE), averaged into hourly weather indices.

Run from the project folder:  python scripts/02_download_weather_era5.py
The first run takes about 7 minutes (15 points, spaced to respect Open-Meteo's limits); later runs use the cache.
"""
import pandas as pd

from wdpt import config, weather


def main():
    print(f"Open-Meteo ERA5: {len(weather.POINTS)} points, {config.START_YEAR} to {config.END_DATE}")
    idx = weather.build_era5_hourly()
    out = config.DATA_PROCESSED / "weather_era5_hourly.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    idx.to_csv(out)
    print(f"\nSaved {len(idx):,} hours to {out.relative_to(config.ROOT)}")

    power_file = config.DATA_PROCESSED / "power_hourly.csv"
    if not power_file.exists():
        print("Run scripts/01_download_energy.py first to compare weather with generation.")
        return
    power = pd.read_csv(power_file, index_col="time_utc", parse_dates=True)
    df = power.join(idx, how="inner")
    year = df.index.tz_convert(config.LOCAL_TZ).year.rename("year")

    def corr(a, b):
        return lambda d: d[a].corr(d[b])

    check = pd.DataFrame({
        "wind_index_vs_wind_gen": df.groupby(year).apply(corr("wind_index", "wind_gw")),
        "solar_index_vs_solar_gen": df.groupby(year).apply(corr("solar_index", "solar_gw")),
        "temp_index_vs_load": df.groupby(year).apply(corr("temp_index", "load_gw")),
        "mean_wind_index_ms": df.groupby(year)["wind_index"].mean(),
        "mean_temp_c": df.groupby(year)["temp_index"].mean(),
    })
    print("\nCorrelations by year (weather vs generation and load):")
    print(check.round(2).to_string())


if __name__ == "__main__":
    main()
