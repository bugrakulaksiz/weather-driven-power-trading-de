"""Phase 2, step 1: the merit order by year, the market-implied cost of gas power, and why prices changed.

Run from the project folder:  python scripts/05_merit_order.py   (needs data/processed/master_hourly.csv, step 4)
Figures are saved to figures/.
"""
import pandas as pd

from wdpt import config, dataset, market, plotting

pd.set_option("display.width", 200)


HIGHLIGHT_YEARS = [2019, 2022, 2026]      # before the crisis, the crisis, the latest year


def plot_curves(curves, path):
    fig, ax = plotting.new_figure()
    years = list(curves.columns)
    for year in years:
        if year not in HIGHLIGHT_YEARS:
            s = curves[year].dropna()
            ax.plot(s.index, s.values, color=plotting.CONTEXT_GRAY, linewidth=1.2)
    for year, color in zip(HIGHLIGHT_YEARS, plotting.CATEGORICAL):
        s = curves[year].dropna()
        label = f"{year} (Jan-Oct)" if year == years[-1] else str(year)
        ax.plot(s.index, s.values, color=color, linewidth=2.4, label=label)
        ax.annotate(label, (s.index[-1], s.values[-1]), xytext=(5, 0), textcoords="offset points",
                    fontsize=8.5, color=plotting.TEXT, va="center")
    ax.plot([], [], color=plotting.CONTEXT_GRAY, linewidth=1.2, label="other years")
    ax.axhline(0, color=plotting.TEXT_2, linewidth=0.8)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    plotting.finish(fig, ax, "The merit order, year by year",
                    "Mean day-ahead price by residual load (load minus wind and solar), Germany-Luxembourg; "
                    "bins with at least 50 hours",
                    "Residual load (GW, 5 GW bins)", "Price (€/MWh)", path)


def plot_implied_cost(series, path):
    fig, ax = plotting.new_figure()
    x = pd.to_datetime(series.index)
    ax.plot(x, series.values, color=plotting.BLUE, linewidth=2)
    ax.set_ylim(bottom=0)
    peak = series.idxmax()
    ax.annotate(f"{series.max():.0f} €/MWh ({peak})", (pd.Timestamp(peak), series.max()),
                xytext=(8, -4), textcoords="offset points", fontsize=8, color=plotting.TEXT)
    last = series.index[-1]
    ax.annotate(f"{series.iloc[-1]:.0f} €/MWh ({last})", (pd.Timestamp(last), series.iloc[-1]),
                xytext=(-10, 10), textcoords="offset points", fontsize=8, color=plotting.TEXT, ha="right")
    low, high = market.GAS_BAND
    plotting.finish(fig, ax, "What gas-fired power costs, read from power prices alone",
                    f"Monthly median price in hours with {low}-{high} GW residual load, where gas plants usually "
                    "set the price",
                    "", "Price (€/MWh)", path)


def plot_decomposition(table, path):
    fig, ax = plotting.new_figure(9, 4.8)
    labels = [f"{a}→{b}" for a, b in table.index]
    x = range(len(labels))
    w = 0.38
    ax.bar([i - w / 2 for i in x], table["curve_shift"], width=w - 0.03, color=plotting.BLUE,
           label="Curve shift: same residual load, different price (fuel, CO2, plant fleet)")
    ax.bar([i + w / 2 for i in x], table["load_mix"], width=w - 0.03, color=plotting.ORANGE,
           label="Residual-load mix: weather, demand, more wind and solar")
    ax.scatter(list(x), table["change"], color=plotting.TEXT, s=28, zorder=3, label="Total change in mean price")
    ax.axhline(0, color=plotting.TEXT_2, linewidth=0.8)
    ax.set_xticks(list(x), labels)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    plotting.finish(fig, ax, "Why the yearly price changed",
                    "Change in mean day-ahead price from one year to the next, January-October of each year, "
                    "split into two parts that add up exactly",
                    "", "€/MWh", path)


def main():
    df = dataset.read_processed("master_hourly.csv")

    curves = market.merit_order_curves(df)
    print("=== 1. Merit order: mean price (€/MWh) by residual load (GW), per year ===")
    print(curves.round(0).to_string())

    shares = market.residual_load_shares(df)
    print("\n=== 2. Share of hours (%) by residual load, per year ===")
    print((shares * 100).round(1).to_string())

    jan_oct = df[df["month_local"] <= 10]                     # 2026 ends in October: compare like with like
    years = sorted(df["year_local"].unique())
    rows = {(a, b): market.decompose_price_change(jan_oct, a, b) for a, b in zip(years[:-1], years[1:])}
    rows[(years[0], years[-1])] = market.decompose_price_change(jan_oct, years[0], years[-1])
    table = pd.DataFrame(rows).T
    table.index.names = ["from", "to"]
    print("\n=== 3. Change in mean price (January-October) = curve shift + residual-load mix ===")
    print(table.round(1).to_string())

    implied = market.implied_gas_cost(df)
    print(f"\n=== 4. Monthly median price at {market.GAS_BAND[0]}-{market.GAS_BAND[1]} GW residual load ===")
    grid = implied.to_frame().assign(year=implied.index.str[:4], month=implied.index.str[5:7])
    print(grid.pivot(index="year", columns="month", values="price_eur_mwh").round(0).to_string())

    plot_curves(curves, config.FIGURES / "fig01_merit_order_by_year.png")
    plot_implied_cost(implied, config.FIGURES / "fig02_implied_gas_power_cost.png")
    plot_decomposition(table.iloc[:-1], config.FIGURES / "fig03_price_change_decomposition.png")
    print(f"\nFigures saved to {config.FIGURES.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
