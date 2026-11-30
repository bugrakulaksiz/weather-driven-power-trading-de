# Published data

`master_hourly.csv.gz` is the hourly table built by `scripts/01`–`04` (1 January 2019 – 31 October 2026, German local
time; the index is UTC). It is stored here so that the analysis can be reproduced without the slow downloads:
`python scripts/00_use_published_data.py` unpacks it to `data/processed/master_hourly.csv`.

Columns: day-ahead price (€/MWh), load and generation by source (GW), ERA5 weather indices (`*_era5`), weather
forecasts made 24 h (`*_fc`) and 48 h (`*_fc48`) ahead, and local calendar columns.

Sources and licences (CC BY 4.0):
- Prices, load, generation: Energy-Charts.info (Fraunhofer ISE); prices from Bundesnetzagentur | SMARD.de
- Weather (ERA5 reanalysis and ECMWF IFS forecasts): Open-Meteo.com; ERA5: Copernicus Climate Change Service
