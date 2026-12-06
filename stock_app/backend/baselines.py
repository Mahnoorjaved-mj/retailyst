"""Baseline forecasts: seasonal naive and ETS (Holt-Winters with a weekly season).

Both work on one daily series (a 1-D array) and return `horizon` values, never below 0.
"""

import warnings

import numpy as np

SEASON = 7
ETS_MIN_DAYS = 28  # ETS needs at least 4 weeks from the first sale; otherwise seasonal naive
Z_80 = 1.2816  # 80% band: 10% below low, 10% above high


def seasonal_naive(history: np.ndarray, horizon: int) -> np.ndarray:
    """Same weekday last week: day h ahead = the value 7 days before it (last week repeats)."""
    history = np.asarray(history, dtype=float)
    if len(history) == 0:
        return np.zeros(horizon)
    if len(history) < SEASON:
        return np.full(horizon, history.mean())
    last_week = history[-SEASON:]
    return np.array([last_week[h % SEASON] for h in range(horizon)])


def naive_errors(history: np.ndarray) -> np.ndarray:
    """In-sample errors of seasonal naive (actual - value a week before)."""
    history = np.asarray(history, dtype=float)
    if len(history) <= SEASON:
        return np.zeros(1)
    return history[SEASON:] - history[:-SEASON]


def band(forecast: np.ndarray, errors: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """80% band from past errors: forecast +/- 1.28 x their spread (recent 8 weeks), >= 0."""
    recent = np.asarray(errors, dtype=float)[-56:]
    spread = float(np.std(recent)) if len(recent) > 1 else 0.0
    low = np.clip(forecast - Z_80 * spread, 0, None)
    high = np.clip(forecast + Z_80 * spread, 0, None)
    return low, high


def ets_forecast(history: np.ndarray, horizon: int) -> tuple[np.ndarray, np.ndarray]:
    """Holt-Winters with an additive weekly season and no trend.

    Returns (forecast, in-sample errors). Falls back to seasonal naive when the series is too
    short or the fit fails. Additive season because many small series have zero days.
    """
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    history = np.asarray(history, dtype=float)
    sold = np.flatnonzero(history > 0)
    if len(sold) == 0 or len(history) - sold[0] < ETS_MIN_DAYS:
        return seasonal_naive(history, horizon), naive_errors(history)
    series = history[sold[0] :]
    if np.allclose(series, series[0]):
        return np.full(horizon, series[0]), np.zeros(1)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = ExponentialSmoothing(
                series,
                trend=None,
                seasonal="add",
                seasonal_periods=SEASON,
                initialization_method="estimated",
            ).fit(use_brute=False)
        values = np.asarray(fit.forecast(horizon), dtype=float)
        if not np.all(np.isfinite(values)):
            raise ValueError("ETS forecast is not finite")
        return np.clip(values, 0, None), series - np.asarray(fit.fittedvalues, dtype=float)
    except Exception:  # noqa: BLE001 - a bad fit must not stop the whole run
        return seasonal_naive(history, horizon), naive_errors(history)
