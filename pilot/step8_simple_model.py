# step8_simple_model.py
# Can weather predict the price? Train on Jan-Sep 2024, test on Oct-Dec 2024.
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.ensemble import HistGradientBoostingRegressor

df = pd.read_csv("data_2024.csv", index_col="time", parse_dates=True).asfreq("1h")
local = df.index.tz_convert("Europe/Berlin")
df["hour"] = local.hour
df["weekday"] = local.day_of_week

# Information that is known BEFORE the day-ahead auction:
df["price_yesterday"] = df["price_eur_mwh"].shift(24)                      # same hour yesterday
df["price_level_7d"] = df["price_eur_mwh"].shift(24).rolling(168).mean()  # average of last 7 days
df = df.dropna(subset=["price_eur_mwh", "price_yesterday", "price_level_7d",
                       "wind_index", "solar_index", "temp_index"])

split = pd.Timestamp("2024-10-01", tz="Europe/Berlin")
train, test = df[df.index < split], df[df.index >= split]

WEATHER = ["wind_index", "solar_index", "temp_index", "hour", "weekday"]
models = {"A: weather + calendar": WEATHER,
          "B: weather + calendar + last 7 days price level": WEATHER + ["price_level_7d"]}


def mae(actual, predicted):
    return (actual - predicted).abs().mean()


print("Test period: Oct-Dec 2024,", len(test), "hours")
print("Mean absolute error (EUR/MWh):")
print("  Baseline: same hour yesterday:", round(mae(test["price_eur_mwh"], test["price_yesterday"]), 1))
predictions = {}
for name, features in models.items():
    model = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, random_state=42)
    model.fit(train[features], train["price_eur_mwh"])
    predictions[name] = pd.Series(model.predict(test[features]), index=test.index)
    print(f"  {name}:", round(mae(test["price_eur_mwh"], predictions[name]), 1))

dec = test[test.index.month == 12]
fig, ax = plt.subplots(figsize=(10, 4))
ax.plot(dec.index, dec["price_eur_mwh"], color="grey", lw=1, label="Actual price")
ax.plot(dec.index, predictions["B: weather + calendar + last 7 days price level"][dec.index],
        color="navy", lw=1, label="Model B")
ax.set_ylabel("EUR/MWh")
ax.set_title("December 2024: actual price vs model (test period)")
ax.legend()
fig.tight_layout()
fig.savefig("figures/fig5_model_december.png", dpi=150)
print("Saved figures/fig5_model_december.png")