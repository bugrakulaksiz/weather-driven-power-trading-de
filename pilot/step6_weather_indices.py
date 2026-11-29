# step6_weather_indices.py
# Average weather over several points into a wind index and a solar index,
# then plot weather against German wind and solar generation.
import time
import requests
import pandas as pd
import matplotlib.pyplot as plt

URL = "https://archive-api.open-meteo.com/v1/archive"
WIND_POINTS = {"north_sea_offshore": (54.40, 6.60), "husum": (54.48, 9.05), "emden": (53.37, 7.21),
               "rostock": (54.09, 12.10), "prignitz": (53.10, 12.10), "magdeburg": (52.13, 11.62)}
SOLAR_POINTS = {"munich": (48.14, 11.58), "stuttgart": (48.78, 9.18),
                "nuremberg": (49.45, 11.08), "leipzig": (51.34, 12.37)}


def download(lat, lon):
    params = {"latitude": lat, "longitude": lon, "start_date": "2024-01-01", "end_date": "2024-12-31",
              "hourly": "wind_speed_100m,shortwave_radiation,temperature_2m",
              "wind_speed_unit": "ms", "timezone": "UTC", "models": "era5"}
    r = requests.get(URL, params=params, timeout=120)
    r.raise_for_status()
    w = pd.DataFrame(r.json()["hourly"])
    w["time"] = pd.to_datetime(w["time"]).dt.tz_localize("UTC")
    w = w.set_index("time")
    w["shortwave_radiation"] = w["shortwave_radiation"].shift(-1)   # same 1-hour fix as step 5
    return w


wind, solar, temp = [], [], []
for name, (lat, lon) in {**WIND_POINTS, **SOLAR_POINTS}.items():
    print("Downloading", name)
    w = download(lat, lon)
    if name in WIND_POINTS:
        wind.append(w["wind_speed_100m"])
    else:
        solar.append(w["shortwave_radiation"])
    temp.append(w["temperature_2m"])
    time.sleep(3)                                  # be polite to the free API

idx = pd.DataFrame({
    "wind_index": pd.concat(wind, axis=1).mean(axis=1),      # m/s
    "solar_index": pd.concat(solar, axis=1).mean(axis=1),    # W/m2
    "temp_index": pd.concat(temp, axis=1).mean(axis=1),      # deg C
})
idx.index.name = "time"
idx.to_csv("weather_indices_2024.csv")

df = pd.read_csv("data_2024.csv", index_col="time", parse_dates=True).join(idx, how="inner")
df["wind_gw"] = df["wind_onshore_gw"] + df["wind_offshore_gw"]
df.to_csv("data_2024.csv")                         # data file now includes weather
print("Correlation wind index vs wind power:", round(df["wind_index"].corr(df["wind_gw"]), 2))
print("Correlation solar index vs solar power:", round(df["solar_index"].corr(df["solar_gw"]), 2))

fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
axes[0].scatter(df["wind_index"], df["wind_gw"], s=3, alpha=0.3, color="teal")
axes[0].set_xlabel("Wind index: mean 100 m wind speed (m/s)")
axes[0].set_ylabel("Wind generation (GW)")
axes[0].set_title("Wind speed -> wind power")
axes[1].scatter(df["solar_index"], df["solar_gw"], s=3, alpha=0.3, color="darkorange")
axes[1].set_xlabel("Solar index: mean irradiance (W/m2)")
axes[1].set_ylabel("Solar generation (GW)")
axes[1].set_title("Irradiance -> solar power")
fig.suptitle("Germany 2024: weather drives renewable generation (each dot = one hour)")
fig.tight_layout()
fig.savefig("figures/fig2_weather_to_generation.png", dpi=150)
print("Saved figures/fig2_weather_to_generation.png")