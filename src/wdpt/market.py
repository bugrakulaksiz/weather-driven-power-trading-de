"""Phase 2: how the German day-ahead price is formed (merit order) and why it changed between years.

Residual load = load - wind - solar: the demand that coal, gas and other controllable plants must cover.
Plants are dispatched from cheapest to most expensive (the merit order), so the price rises with residual load.
"""
import numpy as np
import pandas as pd

from . import config

RESIDUAL_BINS = np.arange(-20, 80, 5)          # GW, 5 GW wide
GAS_BAND = (35, 45)                            # GW of residual load where gas plants usually set the price


def merit_order_curves(df, bins=RESIDUAL_BINS, min_hours=50):
    """Mean price per residual-load bin, one column per year (bins with too few hours are left empty)."""
    binned = pd.cut(df["residual_load_gw"], bins)
    g = df.groupby([binned, df["year_local"]], observed=False)["price_eur_mwh"]
    curves = g.mean().where(g.size() >= min_hours).unstack()
    curves.index = [interval.mid for interval in curves.index]
    curves.index.name = "residual_load_gw"
    return curves


def residual_load_shares(df, bins=RESIDUAL_BINS):
    """Share of hours in each residual-load bin, one column per year."""
    binned = pd.cut(df["residual_load_gw"], bins)
    counts = df.groupby([binned, df["year_local"]], observed=False).size().unstack(fill_value=0)
    counts.index = [interval.mid for interval in counts.index]
    return counts / counts.sum()


def decompose_price_change(df, year_from, year_to, bins=RESIDUAL_BINS):
    """Split the change in mean price between two years into two parts that add up exactly:

    curve_shift   the same residual load became more or less expensive (fuel and CO2 prices, plant fleet)
    load_mix      residual load itself was distributed differently (weather, demand, more wind and solar)

    mean price = sum over bins of share(bin) x price(bin), so
    P_to - P_from = sum share_to x (price_to - price_from)  +  sum (share_to - share_from) x price_from
    Bins that year_from never reached get its price by interpolation from neighbouring bins.
    """
    sub = df[df["year_local"].isin([year_from, year_to])]
    binned = pd.cut(sub["residual_load_gw"], bins)
    price = sub.groupby([binned, sub["year_local"]], observed=False)["price_eur_mwh"].mean().unstack()
    share = sub.groupby([binned, sub["year_local"]], observed=False).size().unstack(fill_value=0)
    share = share / share.sum()
    p_from = price[year_from].interpolate(limit_direction="both")
    p_to = price[year_to].fillna(0)                 # empty bins have zero share in year_to anyway
    curve_shift = (share[year_to] * (p_to - p_from)).sum()
    load_mix = ((share[year_to] - share[year_from]) * p_from).sum()
    mean_from = sub.loc[sub["year_local"] == year_from, "price_eur_mwh"].mean()
    mean_to = sub.loc[sub["year_local"] == year_to, "price_eur_mwh"].mean()
    return pd.Series({"mean_from": mean_from, "mean_to": mean_to, "change": mean_to - mean_from,
                      "curve_shift": curve_shift, "load_mix": load_mix})


def implied_gas_cost(df, band=GAS_BAND):
    """Monthly median price in hours whose residual load is inside the band.

    In these hours gas plants usually set the price, so the series follows fuel and CO2 costs
    with the weather held roughly fixed: a market-implied marginal cost, read from power prices alone.
    """
    low, high = band
    sel = df[(df["residual_load_gw"] >= low) & (df["residual_load_gw"] < high)]
    month = sel.index.tz_convert(config.LOCAL_TZ).strftime("%Y-%m")
    return sel.groupby(month)["price_eur_mwh"].median().rename("price_eur_mwh")


def _longest_run(mask):
    """Longest run of consecutive True values."""
    runs = mask.ne(mask.shift()).cumsum()
    lengths = mask.groupby(runs).sum()
    return int(lengths.max()) if len(lengths) else 0


def negative_price_summary(df):
    """Per year: how often, how deep, how long, and when prices were negative."""
    rows = {}
    for year, g in df.groupby("year_local"):
        neg = g["price_eur_mwh"] < 0
        n = int(neg.sum())
        rows[year] = {
            "negative_hours": n,
            "share_pct": 100 * n / len(g),
            "mean_negative_price": g.loc[neg, "price_eur_mwh"].mean(),
            "lowest_price": g["price_eur_mwh"].min(),
            "longest_run_h": _longest_run(neg),
            "pct_between_10_and_17h": 100 * g.loc[neg, "hour_local"].between(10, 16).mean() if n else float("nan"),
            "pct_on_weekends": 100 * g.loc[neg, "is_weekend"].mean() if n else float("nan"),
        }
    out = pd.DataFrame(rows).T
    out.index.name = "year"
    return out


def negative_hours_by_hour(df):
    """Number of negative-price hours per year (rows) and local hour of day (columns)."""
    neg = df[df["price_eur_mwh"] < 0]
    return neg.groupby(["year_local", "hour_local"]).size().unstack(fill_value=0).reindex(columns=range(24), fill_value=0)


def conditions_in_negative_hours(df, columns):
    """Mean of each column in negative-price hours and in all other hours, per year."""
    label = np.where(df["price_eur_mwh"] < 0, "negative", "other")
    return df.groupby([df["year_local"], label])[columns].mean()


def capture_prices(df):
    """Generation-weighted price that solar and wind actually earned, per year.

    capture price = sum(generation x price) / sum(generation)
    capture rate  = capture price / mean price (baseload); below 1 means the technology produces mostly when power is cheap
    """
    rows = {}
    for year, g in df.groupby("year_local"):
        base = g["price_eur_mwh"].mean()
        row = {"baseload_price": base}
        for tech, col in [("solar", "solar_gw"), ("wind", "wind_gw")]:
            capture = (g[col] * g["price_eur_mwh"]).sum() / g[col].sum()
            row[f"{tech}_capture_price"] = capture
            row[f"{tech}_capture_rate"] = capture / base
            row[f"{tech}_pct_output_at_negative_price"] = 100 * g.loc[g["price_eur_mwh"] < 0, col].sum() / g[col].sum()
        rows[year] = row
    out = pd.DataFrame(rows).T
    out.index.name = "year"
    return out


def low_residual_price_vs_gas(df, max_residual_gw=10, min_hours=30):
    """Monthly mean price in hours with very little residual load, next to the implied gas power cost."""
    month = pd.Series(df.index.tz_convert(config.LOCAL_TZ).strftime("%Y-%m"), index=df.index)
    low = df[df["residual_load_gw"] < max_residual_gw]
    g = low.groupby(month[low.index])["price_eur_mwh"]
    out = pd.DataFrame({"low_residual_price": g.mean(), "hours": g.size(),
                        "pct_negative": low.groupby(month[low.index])["price_eur_mwh"].apply(lambda s: 100 * (s < 0).mean())})
    out = out.reindex(implied_gas_cost(df).index)
    out["implied_gas_cost"] = implied_gas_cost(df)
    too_few = out["hours"].fillna(0) < min_hours
    out.loc[too_few, ["low_residual_price", "pct_negative"]] = np.nan     # too few hours for a stable mean
    out["hours"] = out["hours"].fillna(0).astype(int)
    out.index.name = "month"
    return out
