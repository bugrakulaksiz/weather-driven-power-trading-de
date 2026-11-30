"""Phase 2, step 2: negative prices, what solar and wind actually earn (capture prices),
and why very low residual load no longer means very low prices in 2026.

Run from the project folder:  python scripts/06_negative_prices_and_capture.py   (needs step 4)
Figures are saved to figures/.
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from wdpt import config, dataset, market, plotting

pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)

CONDITION_COLUMNS = ["solar_gw", "wind_gw", "load_gw", "residual_load_gw", "net_import_gw",
                     "pumped_storage_use_gw", "lignite_gw", "gas_gw", "biomass_gw"]


def plot_negative_heatmap(table, path):
    fig, ax = plotting.new_figure(9, 4.6)
    ax.grid(False)
    cmap = LinearSegmentedColormap.from_list("blues", ["#f4f8fd", "#93bff2", plotting.BLUE, "#0b386b"])
    im = ax.imshow(table.values, aspect="auto", cmap=cmap, interpolation="nearest")
    ax.set_xticks(range(0, 24, 2), [f"{h:02d}" for h in range(0, 24, 2)])
    ax.set_yticks(range(len(table.index)), [str(y) for y in table.index])
    cbar = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cbar.set_label("Negative-price hours", color=plotting.TEXT_2, fontsize=8.5)
    cbar.ax.tick_params(labelsize=8, colors=plotting.TEXT_2)
    cbar.outline.set_visible(False)
    plotting.finish(fig, ax, "Negative prices moved to midday",
                    "Number of hours with a negative day-ahead price, by year and hour of the day (German local time); "
                    "2026 is January-October",
                    "Hour of the day (start of hour)", "", path)


def plot_capture_rates(table, path):
    fig, ax = plotting.new_figure(9, 4.8)
    years = table.index.astype(int)
    for col, color, name in [("wind_capture_rate", plotting.BLUE, "Wind"),
                             ("solar_capture_rate", plotting.ORANGE, "Solar")]:
        ax.plot(years, table[col] * 100, color=color, linewidth=2.2, marker="o", markersize=5, label=name)
        ax.annotate(f"{name} {table[col].iloc[-1] * 100:.0f}%", (years[-1], table[col].iloc[-1] * 100),
                    xytext=(8, 0), textcoords="offset points", fontsize=8.5, color=plotting.TEXT, va="center")
    ax.axhline(100, color=plotting.TEXT_2, linewidth=0.8, linestyle="--")
    ax.annotate("average price of the year = 100%", (years[0], 100), xytext=(0, 5), textcoords="offset points",
                fontsize=8, color=plotting.TEXT_2)
    ax.set_ylim(40, 110)
    ax.set_xlim(years[0] - 0.3, years[-1] + 1.2)
    ax.set_xticks(list(years))
    ax.legend(frameon=False, fontsize=8.5, loc="lower left")
    plotting.finish(fig, ax, "Solar earns less and less of the average price",
                    "Capture rate: generation-weighted price that each technology earned, as % of the year's mean "
                    "day-ahead price; 2026 is January-October",
                    "", "Capture rate (%)", path)


def plot_low_residual(table, path):
    fig, ax = plotting.new_figure(9, 4.8)
    t = table                                       # months with too few low-residual hours stay empty
    x = pd.to_datetime(t.index)
    ax.plot(x, t["implied_gas_cost"], color=plotting.BLUE, linewidth=2,
            label="Implied cost of gas-fired power (price at 35-45 GW residual load)")
    ax.plot(x, t["low_residual_price"], color=plotting.ORANGE, linewidth=2, marker="o", markersize=4,
            label="Mean price when residual load is below 10 GW")
    ax.axhline(0, color=plotting.TEXT_2, linewidth=0.8)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    plotting.finish(fig, ax, "In 2026 even surplus hours got more expensive with gas",
                    "Monthly values, January 2023 to October 2026; months with fewer than 30 low-residual hours "
                    "are left out",
                    "", "€/MWh", path)


def main():
    df = dataset.read_processed("master_hourly.csv")

    print("=== 1. Negative prices by year ===")
    print(market.negative_price_summary(df).round(1).to_string())

    by_hour = market.negative_hours_by_hour(df)
    print("\n=== 2. Negative-price hours by local hour of the day ===")
    print(by_hour.to_string())

    print("\n=== 3. Mean conditions (GW) in negative-price hours vs all other hours, 2023 onwards ===")
    print(market.conditions_in_negative_hours(df[df["year_local"] >= 2023], CONDITION_COLUMNS).round(1).to_string())

    capture = market.capture_prices(df)
    print("\n=== 4. Capture prices (€/MWh) and capture rates ===")
    print(capture.round(2).to_string())

    low = market.low_residual_price_vs_gas(df[df["year_local"] >= 2023])
    print("\n=== 5. Hours with residual load below 10 GW: monthly mean price vs implied gas power cost ===")
    print(low.round(1).to_string())
    print(f"Correlation of the two monthly series (months with at least 30 such hours): "
          f"{low['low_residual_price'].corr(low['implied_gas_cost']):.2f}")

    plot_negative_heatmap(by_hour, config.FIGURES / "fig04_negative_prices_by_hour.png")
    plot_capture_rates(capture, config.FIGURES / "fig05_capture_rates.png")
    plot_low_residual(low, config.FIGURES / "fig06_low_residual_price_vs_gas.png")
    print(f"\nFigures saved to {config.FIGURES.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
