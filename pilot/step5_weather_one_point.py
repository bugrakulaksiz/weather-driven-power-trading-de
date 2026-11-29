# step5_weather_one_point.py
# Download 2024 hourly weather (ERA5) for one windy point in northern Germany
# and compare its wind speed with German wind power and with the price.
import requests
import pandas as pd

URL = "https://archive-api.open-meteo.com/v1/archive"
params = {
    "latitude": 54.0, "longitude": 9.5,      # Schleswig-Holstein, wind country
    "start_date": "2024-01-01", "end_date": "2024-12-31",
    "hourly": "wind_speed_100m,shortwave_radiation,temperature_2m",
    "wind_speed_unit": "ms", "timezone": "UTC", "models": "era5",
}
response = requests.get(URL, params=params, timeout=120)
response.raise_for_status()
h = response.json()["hourly"]

weather = pd.DataFrame(h)
weather["time"] = pd.to_datetime(weather["time"]).dt.tz_localize("UTC")
weather = weather.set_index("time")
# Radiation is the mean of the PRECEDING hour; power data mark the START of the hour.
weather["shortwave_radiation"] = weather["shortwave_radiation"].shift(-1)
weather.to_csv("weather_one_point_2024.csv")
print(weather.head())

df = pd.read_csv("data_2024.csv", index_col="time", parse_dates=True)
df = df.join(weather, how="inner")
df["wind_gw"] = df["wind_onshore_gw"] + df["wind_offshore_gw"]
print("Rows:", len(df))
print("Correlation wind speed vs German wind power:",
      round(df["wind_speed_100m"].corr(df["wind_gw"]), 2))
print("Correlation wind speed vs price:",
      round(df["wind_speed_100m"].corr(df["price_eur_mwh"]), 2))