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
    preds = []
    for month in test_months:
        train = (months < month).to_numpy()
        test = (months == month).to_numpy()
        preds.append(fit_predict(features[train], target[train], features[test], params))
    return pd.concat(preds)


def fit_predict(train_features, train_target, test_features, params=MODEL_PARAMS):
    """Train one model on the deviation from the 7-day price level and forecast the test rows."""
    model = HistGradientBoostingRegressor(**params)
    model.fit(train_features, train_target - train_features["price_level_7d"])
    return pd.Series(model.predict(test_features) + test_features["price_level_7d"].to_numpy(),
                     index=test_features.index)


def errors(forecasts, actual):
    """MAE and RMSE (€/MWh) of each forecast column."""
    err = forecasts.sub(actual, axis=0)
    return pd.DataFrame({"MAE": err.abs().mean(), "RMSE": np.sqrt((err ** 2).mean())})


def monthly_mae(forecasts, actual):
    month = forecasts.index.tz_convert(config.LOCAL_TZ).strftime("%Y-%m")
    return forecasts.sub(actual, axis=0).abs().groupby(month).mean()


def errors_by_hour(forecast, naive, actual):
    """MAE of the model and the naive forecast, and the model's mean error (bias), by local hour of the day."""
    hour = forecast.index.tz_convert(config.LOCAL_TZ).hour
    err = forecast - actual
    return pd.DataFrame({"model_MAE": err.abs().groupby(hour).mean(),
                         "naive_MAE": (naive - actual).abs().groupby(hour).mean(),
                         "model_bias": err.groupby(hour).mean()}).rename_axis("hour")


def errors_by_regime(forecast, naive, actual, top_share=0.05):
    """Errors in negative-price hours, the most expensive hours and all other hours.

    bias > 0: the forecast was too high on average; bias < 0: too low.
    """
    top = actual >= actual.quantile(1 - top_share)
    regime = pd.Series(np.select([actual < 0, top], ["negative price", f"top {top_share:.0%} prices"], "other hours"),
                       index=actual.index)
    err = forecast - actual
    return pd.DataFrame({"hours": err.groupby(regime).size(), "model_MAE": err.abs().groupby(regime).mean(),
                         "model_bias": err.groupby(regime).mean(),
                         "naive_MAE": (naive - actual).abs().groupby(regime).mean()}).rename_axis("regime")


def typical_week(forecast, actual):
    """The Monday-to-Sunday week whose model MAE is closest to the median of all complete weeks."""
    local = forecast.index.tz_convert(config.LOCAL_TZ)
    week_start = (local.normalize() - pd.to_timedelta(local.day_of_week, unit="D")).tz_localize(None)
    weekly = (forecast - actual).abs().groupby(week_start).agg(["mean", "size"])
    weekly = weekly[weekly["size"] >= 167]
    return (weekly["mean"] - weekly["mean"].median()).abs().idxmin()


# ---------------------------------------------------------------------------------------------------------------
# Probabilistic forecasts: ranges instead of single values
# ---------------------------------------------------------------------------------------------------------------

def walk_forward_quantiles(features, target, months, test_months, quantiles=(0.1, 0.5, 0.9)):
    """One gradient-boosting model per quantile, each trained walk-forward like the point forecast.

    The 0.1 quantile is the price the actual price should fall below in 10 % of hours, and so on. The columns are
    sorted row by row, so that a lower quantile is never above a higher one.
    """
    out = {q: walk_forward(features, target, months, test_months,
                           params=dict(MODEL_PARAMS, loss="quantile", quantile=q)) for q in quantiles}
    q = pd.DataFrame(out)
    return pd.DataFrame(np.sort(q.to_numpy(), axis=1), index=q.index, columns=q.columns)


def calibrate_interval(lower, upper, actual, months, window=3, alpha=0.2):
    """Widen (or narrow) a raw interval using the model's own recent out-of-sample errors.

    For each month, look at the previous `window` months, which were already forecast out of sample:
    by how much did the actual price fall below the lower bound, or rise above the upper bound? The bounds are moved
    by the (1 - alpha/2) quantile of those misses, separately for each side (prices are skewed: spikes go up).
    This is split conformal prediction applied month by month. It uses only past errors, so it can run in real time;
    months without `window` earlier months stay empty.
    """
    month_list = sorted(months.unique())
    lo = pd.Series(np.nan, index=lower.index)
    hi = pd.Series(np.nan, index=upper.index)
    for i, month in enumerate(month_list):
        if i < window:
            continue
        cal = months.isin(month_list[i - window:i])
        n = int(cal.sum())
        level = min(1.0, (1 - alpha / 2) * (1 + 1 / n))
        shift_lo = np.quantile((lower[cal] - actual[cal]).to_numpy(), level)
        shift_hi = np.quantile((actual[cal] - upper[cal]).to_numpy(), level)
        now = months == month
        lo[now] = lower[now] - shift_lo
        hi[now] = upper[now] + shift_hi
    return lo, hi


def interval_quality(lower, upper, actual, alpha=0.2):
    """Coverage (share of hours inside), mean width and the interval score.

    The interval score (Gneiting & Raftery 2007) is the width plus a penalty of 2/alpha times the distance by which
    the actual price falls outside: lower is better, and it rewards intervals that are narrow AND reliable.
    """
    below = (lower - actual).clip(lower=0)
    above = (actual - upper).clip(lower=0)
    return pd.Series({
        "coverage_pct": 100 * ((actual >= lower) & (actual <= upper)).mean(),
        "mean_width": (upper - lower).mean(),
        "interval_score": ((upper - lower) + 2 / alpha * (below + above)).mean(),
    })
