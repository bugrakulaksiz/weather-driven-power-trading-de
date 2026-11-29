# step7_negative_prices_and_wind_days.py
# When do prices go negative, and how do windy and calm days differ?
import pandas as pd
import matplotlib.pyplot as plt

df = pd.read_csv("data_2024.csv", index_col="time", parse_dates=True)
local = df.index.tz_convert("Europe/Berlin")      # German local time
df["hour"] = local.hour
df["date"] = local.date

# 1) When do negative prices happen?
neg = df[df["price_eur_mwh"] < 0]
print("Negative-price hours:", len(neg))
print("Share between 10:00 and 16:59 local time:",
      round(neg["hour"].between(10, 16).mean() * 100), "%")
print("Mean solar generation in negative hours (GW):", round(neg["solar_gw"].mean(), 1))
print("Mean solar generation in all hours (GW):", round(df["solar_gw"].mean(), 1))

counts = neg["hour"].value_counts().reindex(range(24), fill_value=0)
fig, ax = plt.subplots(figsize=(8, 4))
ax.bar(counts.index, counts.values, color="navy")
ax.set_xlabel("Hour of day (German local time)")
ax.set_ylabel("Number of negative-price hours")
ax.set_title("Germany 2024: when prices go negative")
ax.set_xticks(range(0, 24, 2))
fig.tight_layout()
fig.savefig("figures/fig3_negative_prices_by_hour.png", dpi=150)

# 2) Windy days vs calm days
daily_wind = df.groupby("date")["wind_index"].mean()
calm_days = daily_wind[daily_wind <= daily_wind.quantile(0.2)].index
windy_days = daily_wind[daily_wind >= daily_wind.quantile(0.8)].index
calm = df[df["date"].isin(calm_days)]
windy = df[df["date"].isin(windy_days)]
print("Mean price on the calmest 20 % of days:", round(calm["price_eur_mwh"].mean(), 1), "EUR/MWh")
print("Mean price on the windiest 20 % of days:", round(windy["price_eur_mwh"].mean(), 1), "EUR/MWh")

fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(calm.groupby("hour")["price_eur_mwh"].mean(), color="firebrick", lw=2, label="Calmest 20 % of days")
ax.plot(windy.groupby("hour")["price_eur_mwh"].mean(), color="teal", lw=2, label="Windiest 20 % of days")
ax.axhline(0, color="grey", lw=0.8)
ax.set_xlabel("Hour of day (German local time)")
ax.set_ylabel("Mean day-ahead price (EUR/MWh)")
ax.set_title("Germany 2024: daily price shape on calm vs windy days")
ax.set_xticks(range(0, 24, 2))
ax.legend()
fig.tight_layout()
fig.savefig("figures/fig4_calm_vs_windy_days.png", dpi=150)
print("Saved figures/fig3_negative_prices_by_hour.png and fig4_calm_vs_windy_days.png")