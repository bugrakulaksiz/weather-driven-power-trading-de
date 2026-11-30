"""Phase 1, step 1: download German prices and generation (2019 to END_DATE) into one hourly table.

Run from the project folder:  python scripts/01_download_energy.py
The first run takes about 10 minutes (the API allows ~2 requests per minute); later runs use the cache.
"""
from wdpt import config, energy_charts


def main():
    years = range(config.START_YEAR, int(config.END_DATE[:4]) + 1)
    print(f"Energy-Charts: prices and generation {config.START_YEAR}-{config.END_DATE[:4]}")
    df = energy_charts.build_hourly(years)

    out = config.DATA_PROCESSED / "power_hourly.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out)
    print(f"\nSaved {len(df):,} hours to {out.relative_to(config.ROOT)}\n")

    year = df.index.tz_convert(config.LOCAL_TZ).year.rename("year")
    summary = df.groupby(year).agg(
        hours=("price_eur_mwh", "size"),
        missing_price=("price_eur_mwh", lambda s: int(s.isna().sum())),
        mean_price=("price_eur_mwh", "mean"),
        negative_hours=("price_eur_mwh", lambda s: int((s < 0).sum())),
        load_gw=("load_gw", "mean"),
        wind_gw=("wind_gw", "mean"),
        solar_gw=("solar_gw", "mean"),
        residual_gw=("residual_load_gw", "mean"),
    )
    print(summary.round(1).to_string())


if __name__ == "__main__":
    main()
