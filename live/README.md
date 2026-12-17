# Live forecasts

A GitHub Actions job forecasts the hourly day-ahead prices for Germany-Luxembourg with the project's model, one
delivery day at a time, always before that day's auction closes (12:00 Berlin time on the day before), and commits
each forecast here. The commit time and the `created_utc` column prove that the forecast was made before the prices
were known; forecasts are never changed afterwards. Later runs score them against the actual prices.

No delivery day has been scored yet.
