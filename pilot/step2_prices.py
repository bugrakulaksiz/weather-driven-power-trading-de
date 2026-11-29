# step2_prices.py
# Download German day-ahead electricity prices for 2024 and take a first look.
import requests
import pandas as pd

URL = "https://api.energy-charts.info/price"
params = {"bzn": "DE-LU", "start": "2024-01-01", "end": "2024-12-31"}

response = requests.get(URL, params=params, timeout=120)
response.raise_for_status()          # stop with an error if the download failed
data = response.json()

prices = pd.DataFrame({
    "time": pd.to_datetime(data["unix_seconds"], unit="s", utc=True),
    "price_eur_mwh": data["price"],
})
prices = prices.set_index("time")
prices.to_csv("prices_2024.csv")

print(prices.head())
print("Rows:", len(prices))
print(prices["price_eur_mwh"].describe())
print("Hours with negative price:", (prices["price_eur_mwh"] < 0).sum())