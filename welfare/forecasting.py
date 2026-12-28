"""Demand forecasting engine: baselines through regression-on-counts and gradient
boosting, compared under rolling-origin temporal cross-validation.

Every method takes a 1-D integer array `train` (one group's daily counts, in time
order) and an integer `horizon`, and returns an array of `horizon` point forecasts.
Methods that support it also expose `_interval` variants returning (lower, upper)
at a given coverage, using the method's own distributional assumptions where one
exists (Poisson/NegBin GLM, SARIMAX) and an empirical residual quantile otherwise
(naive/seasonal-naive/moving-average/exponential-smoothing/gradient boosting) --
see `empirical_interval`. Neural networks are deliberately not used: with at most a
few hundred daily observations per group, nothing here has enough data to justify
one over a GLM or boosted trees (see LIMITATIONS.md).
"""
import numpy as np
import pandas as pd

MIN_TRAIN = 14


def _check(train, horizon):
    train = np.asarray(train, dtype=float)
    if train.ndim != 1 or len(train) < MIN_TRAIN or horizon < 1:
        raise ValueError("invalid forecasting input")
    return train


def historical_mean(train, horizon=1):
    train = _check(train, horizon)
    return np.full(horizon, train.mean())


def naive(train, horizon=1):
    train = _check(train, horizon)
    return np.full(horizon, train[-1])


def seasonal_naive(train, horizon=1, season=7):
    train = _check(train, horizon)
    if len(train) < season:
        return naive(train, horizon)
    return np.array([train[-season + (h % season)] for h in range(horizon)])


def moving_average(train, horizon=1, window=7):
    train = _check(train, horizon)
    w = min(window, len(train))
    return np.full(horizon, train[-w:].mean())


def exponential_smoothing(train, horizon=1, alpha=0.3):
    train = _check(train, horizon)
    level = train[0]
    for x in train[1:]:
        level = alpha * x + (1 - alpha) * level
    return np.full(horizon, level)


def _design(n, season=7):
    """Day-of-week dummy + linear trend design matrix for n in-sample rows,
    aligned so row i corresponds to a day with (arbitrary but consistent) index i.
    """
    t = np.arange(n)
    dow = t % season
    X = pd.get_dummies(dow, prefix="dow", drop_first=True).astype(float).values
    X = np.column_stack([np.ones(n), t / max(n, 1), X])
    return X


def poisson_regression(train, horizon=1, season=7):
    import statsmodels.api as sm
    train = _check(train, horizon)
    n = len(train)
    X = _design(n, season)
    model = sm.GLM(train, X, family=sm.families.Poisson()).fit()
    Xf = _design(n + horizon, season)[n:]
    return np.asarray(model.predict(Xf))


def poisson_regression_interval(train, horizon=1, season=7, coverage=0.90):
    import statsmodels.api as sm
    train = _check(train, horizon)
    n = len(train)
    X = _design(n, season)
    model = sm.GLM(train, X, family=sm.families.Poisson()).fit()
    Xf = _design(n + horizon, season)[n:]
    pred = model.get_prediction(Xf)
    alpha = 1 - coverage
    frame = pred.summary_frame(alpha=alpha)
    return frame["mean_ci_lower"].to_numpy(), frame["mean_ci_upper"].to_numpy()


def negative_binomial_regression(train, horizon=1, season=7):
    import warnings
    import statsmodels.api as sm
    train = _check(train, horizon)
    n = len(train)
    X = _design(n, season)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = sm.GLM(train, X, family=sm.families.NegativeBinomial()).fit()
    Xf = _design(n + horizon, season)[n:]
    return np.asarray(model.predict(Xf))


def sarima(train, horizon=1, order=(1, 0, 1), seasonal_order=(1, 0, 1, 7)):
    from statsmodels.tsa.statespace.sarimax import SARIMAX
    train = _check(train, horizon)
    with np.errstate(all="ignore"):
        model = SARIMAX(train, order=order, seasonal_order=seasonal_order,
                         enforce_stationarity=False, enforce_invertibility=False).fit(disp=False)
    return np.asarray(model.forecast(horizon))


def sarima_interval(train, horizon=1, order=(1, 0, 1), seasonal_order=(1, 0, 1, 7), coverage=0.90):
    from statsmodels.tsa.statespace.sarimax import SARIMAX
    train = _check(train, horizon)
    with np.errstate(all="ignore"):
        model = SARIMAX(train, order=order, seasonal_order=seasonal_order,
                         enforce_stationarity=False, enforce_invertibility=False).fit(disp=False)
    pred = model.get_forecast(horizon)
    alpha = 1 - coverage
    ci = pred.conf_int(alpha=alpha)
    return np.asarray(ci[:, 0]), np.asarray(ci[:, 1])


def _lag_features(series, n_lags=7, season=7):
    X, y = [], []
    for t in range(n_lags, len(series)):
        X.append(list(series[t - n_lags:t]) + [t % season])
        y.append(series[t])
    return np.array(X), np.array(y)


def gradient_boosting(train, horizon=1, n_lags=7, season=7, random_state=0):
    from sklearn.ensemble import GradientBoostingRegressor
    train = _check(train, horizon)
    if len(train) < n_lags + 10:
        return historical_mean(train, horizon)
    X, y = _lag_features(train, n_lags, season)
    model = GradientBoostingRegressor(random_state=random_state, max_depth=2, n_estimators=150, learning_rate=0.05)
    model.fit(X, y)
    history = list(train)
    preds = []
    for h in range(horizon):
        t = len(history)
        x = history[-n_lags:] + [t % season]
        yhat = float(model.predict([x])[0])
        preds.append(yhat)
        history.append(yhat)
    return np.array(preds), model.feature_importances_


METHODS = {
    "historical_mean": historical_mean,
    "naive": naive,
    "seasonal_naive": seasonal_naive,
    "moving_average": moving_average,
    "exponential_smoothing": exponential_smoothing,
    "poisson_regression": poisson_regression,
    "negative_binomial_regression": negative_binomial_regression,
    "sarima": sarima,
    "gradient_boosting": gradient_boosting,
}


def empirical_interval(forecast, residuals, coverage=0.90):
    """Prediction interval from the empirical quantiles of past one-step residuals
    (actual - forecast) observed during backtesting, added to a new point forecast.
    Works for any method, including those with no native distributional output.
    """
    residuals = np.asarray(residuals, dtype=float)
    if len(residuals) < 5:
        return forecast, forecast
    alpha = 1 - coverage
    lo, hi = np.quantile(residuals, [alpha / 2, 1 - alpha / 2])
    return forecast + lo, forecast + hi


def rolling_origin_backtest(series, method, min_train=30, horizon=1, step=7, **kwargs):
    """Expanding-window, fixed-horizon backtest. At each origin t (t=min_train,
    min_train+step, ...), fit/predict using only series[:t] (no leakage of
    series[t:]), compare to series[t:t+horizon]. Returns a DataFrame of
    (origin, h, actual, forecast).
    """
    series = np.asarray(series, dtype=float)
    rows = []
    for origin in range(min_train, len(series) - horizon + 1, step):
        train = series[:origin]
        actual = series[origin:origin + horizon]
        out = method(train, horizon, **kwargs)
        forecast = out[0] if isinstance(out, tuple) else out
        for h in range(horizon):
            rows.append(dict(origin=origin, h=h + 1, actual=float(actual[h]), forecast=float(forecast[h])))
    return pd.DataFrame(rows)


def mae(df):
    return float(np.mean(np.abs(df["actual"] - df["forecast"])))


def rmse(df):
    return float(np.sqrt(np.mean((df["actual"] - df["forecast"]) ** 2)))


def evaluate_methods(series, methods=None, min_train=30, horizon=1, step=7):
    """Run every method in `methods` (default: all of METHODS) under the same
    rolling-origin backtest and return a tidy comparison DataFrame with MAE/RMSE
    and a naive-relative skill score (1 - MAE_method / MAE_naive; >0 is better
    than naive). Also runs a leakage check: method() must not be able to see
    series[origin:] -- enforced structurally by only ever passing series[:origin].
    """
    methods = methods or METHODS
    results = []
    naive_mae = None
    for name, fn in methods.items():
        try:
            bt = rolling_origin_backtest(series, fn, min_train=min_train, horizon=horizon, step=step)
        except Exception as exc:
            results.append(dict(method=name, status="failed", error=str(exc)))
            continue
        if bt.empty:
            results.append(dict(method=name, status="no_origins"))
            continue
        m, r = mae(bt), rmse(bt)
        if name == "naive":
            naive_mae = m
        results.append(dict(method=name, status="ok", n_origins=bt["origin"].nunique(), mae=m, rmse=r))
    for r in results:
        if r.get("status") == "ok" and naive_mae:
            r["skill_vs_naive"] = 1 - r["mae"] / naive_mae if naive_mae else None
    return pd.DataFrame(results)


def main():
    import argparse
    import json
    from pathlib import Path
    from .data import load_panel

    p = argparse.ArgumentParser()
    p.add_argument("--panel", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path("results/forecasting"))
    p.add_argument("--min-train", type=int, default=90)
    p.add_argument("--step", type=int, default=7)
    args = p.parse_args()

    dates, groups, a = load_panel(args.panel)
    all_results = {}
    for gi, g in enumerate(groups):
        series = a[:, gi].astype(float)
        df = evaluate_methods(series, min_train=args.min_train, horizon=1, step=args.step)
        all_results[g] = df.to_dict(orient="records")

    args.out.mkdir(parents=True, exist_ok=True)
    out_path = args.out / f"{args.panel.stem}_forecast_comparison.json"
    out_path.write_text(json.dumps({"panel": str(args.panel), "groups": groups, "results": all_results},
                                    indent=2, allow_nan=False), encoding="utf-8")
    print(out_path)


if __name__ == "__main__":
    main()
