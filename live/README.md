# Live forecasts

Every morning, before the day-ahead auction closes at 12:00 Berlin time, a GitHub Actions job forecasts the next
day's 24 hourly prices for Germany-Luxembourg with the project's model and commits the forecast here. The commit time
proves that the forecast was made before the prices were known; forecasts are never changed afterwards. Each later
run scores them against the actual prices.

The first forecast is made on the morning of 1 December 2026, for delivery on 2 December 2026.
