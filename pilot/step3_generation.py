# step3_generation.py
# Download German electricity load and wind/solar generation for 2024,
# then compute the residual load (load - wind - solar).
import requests
import pandas as pd

URL = "https://api.energy-charts.info/public_power"
params = {"country": "de", "start": "2024-01-01", "end": "2024-12-31"}

response = requests.get(URL, params=params, timeout=300)
response.raise_for_status()
data = response.json()

time = pd.to_datetime(data["unix_seconds"], unit="s", utc=True)
power = pd.DataFrame({p["name"]: p["data"] for p in data["production_types"]}, index=time)
print("Series in the data:", list(power.columns))

# The data come in 15-minute steps: average them to hourly values, like the prices.
power = power.resample("1h").mean()

gen = pd.DataFrame(index=power.index)
gen["load_gw"] = power["Load"] / 1000                  # MW -> GW
gen["wind_onshore_gw"] = power["Wind onshore"] / 1000
gen["wind_offshore_gw"] = power["Wind offshore"] / 1000
gen["solar_gw"] = power["Solar"] / 1000
gen["residual_load_gw"] = (gen["load_gw"] - gen["wind_onshore_gw"]
                           - gen["wind_offshore_gw"] - gen["solar_gw"])
gen.index.name = "time"
gen.to_csv("generation_2024.csv")

print(gen.head())
print("Rows:", len(gen))
print(gen.describe().round(1))