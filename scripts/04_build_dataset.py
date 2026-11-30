"""Phase 1, step 4: join all data into one hourly table and check its quality.

Run from the project folder:  python scripts/04_build_dataset.py   (needs the outputs of steps 1 to 3)
"""
import pandas as pd

from wdpt import config, dataset, quality

pd.set_option("display.width", 200)


def section(title):
    print(f"\n=== {title} ===")


def main():
    df = dataset.build_master()
    out = config.DATA_PROCESSED / "master_hourly.csv"
    df.to_csv(out)
    print(f"Saved {len(df):,} hours x {df.shape[1]} columns to {out.relative_to(config.ROOT)}")

    section("1. Time index (UTC)")
    print(quality.time_index(df).to_string())

    section("2. Hours per local day (expect 23 and 25 once per year each)")
    print(quality.local_day_lengths(df).to_string())

    section("3. Missing values by year (forecast archive starts in 2024)")
    cols = ["price_eur_mwh", "load_gw", "wind_gw", "solar_gw", "gas_gw",
            "wind_index_era5", "solar_index_era5", "temp_index_era5",
            "wind_index_fc", "solar_index_fc", "temp_index_fc"]
    print(quality.missing_by_year(df, cols).to_string())

    section("4. Plausibility bounds")
    print(quality.out_of_bounds(df).round(2).to_string())

    section("5. Stuck values (same value hour after hour)")
    print(quality.stuck_values(df).to_string())

    section("6. Solar generation when it is dark")
    print(quality.solar_at_night(df).to_string())

    section("7. Forecast minus ERA5 by month (bias and mean absolute error)")
    print(quality.forecast_error_by_month(df).round(2).to_string())


if __name__ == "__main__":
    main()
