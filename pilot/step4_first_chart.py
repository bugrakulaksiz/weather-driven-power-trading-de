# step4_first_chart.py
# Join prices with residual load and plot one against the other.
import pandas as pd
import matplotlib.pyplot as plt

prices = pd.read_csv("prices_2024.csv", index_col="time", parse_dates=True)
gen = pd.read_csv("generation_2024.csv", index_col="time", parse_dates=True)

df = prices.join(gen, how="inner")      # keep hours that exist in both tables
df.to_csv("data_2024.csv")
print("Rows after joining:", len(df))
corr = df["price_eur_mwh"].corr(df["residual_load_gw"])
print("Correlation price vs residual load:", round(corr, 2))

fig, ax = plt.subplots(figsize=(8, 5))
ax.scatter(df["residual_load_gw"], df["price_eur_mwh"], s=3, alpha=0.3)
ax.axhline(0, color="grey", linewidth=0.8)
ax.set_xlabel("Residual load = load - wind - solar (GW)")
ax.set_ylabel("Day-ahead price (EUR/MWh)")
ax.set_title("Germany 2024: price vs residual load (each dot = one hour)")
ax.set_ylim(-150, 400)
fig.tight_layout()
fig.savefig("figures/fig1_price_vs_residual_load.png", dpi=150)
print("Saved figures/fig1_price_vs_residual_load.png")