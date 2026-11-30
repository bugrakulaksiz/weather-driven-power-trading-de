"""Day-ahead price forecasts: naive baselines and a gradient-boosting model, tested walk-forward.

Walk-forward: for every test month, the model is trained only on data before that month and then forecasts the
whole month. This mimics using the model in real time and never lets it see the future.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from . import config

MODEL_PARAMS = dict(max_iter=400, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=40,
                    l2_regularization=1.0, random_state=0)


def naive_forecasts(features):
    """Standard benchmarks of electricity price forecasting.

    same_hour_yesterday   price of the same hour on D-1
    same_hour_last_week   price of the same hour on D-7
    naive_weekly_mix      D-7 for Monday, Saturday and Sunday (their day before is a different kind of day), else D-1
    """
    weekly = features["weekday"].isin([0, 5, 6])
    return pd.DataFrame({
        "same_hour_yesterday": features["price_same_hour_d1"],
        "same_hour_last_week": features["price_same_hour_d7"],
        "naive_weekly_mix": np.where(weekly, features["price_same_hour_d7"], features["price_same_hour_d1"]),
    }, index=features.index)


def walk_forward(features, target, months, test_months, params=MODEL_PARAMS):
    """Monthly walk-forward forecasts with an expanding training window.

    The model learns the price minus the mean price of the last 7 days. Tree models cannot predict values outside
    the range they were trained on; learning the deviation from the recent level lets the forecast follow fuel price
    moves such as the 2026 gas price rise.
    """
    level = features["price_level_7d"]
    preds = []
    for month in test_months:
        train = (months < month).to_numpy()
        test = (months == month).to_numpy()
        model = HistGradientBoostingRegressor(**params)
        model.fit(features[train], target[train] - level[train])
        preds.append(pd.Series(model.predict(features[test]) + level[test].to_numpy(), index=features.index[test]))
    return pd.concat(preds)


def errors(forecasts, actual):
    """MAE and RMSE (€/MWh) of each forecast column."""
    err = forecasts.sub(actual, axis=0)
    return pd.DataFrame({"MAE": err.abs().mean(), "RMSE": np.sqrt((err ** 2).mean())})


def monthly_mae(forecasts, actual):
    month = forecasts.index.tz_convert(config.LOCAL_TZ).strftime("%Y-%m")
    return forecasts.sub(actual, axis=0).abs().groupby(month).mean()
