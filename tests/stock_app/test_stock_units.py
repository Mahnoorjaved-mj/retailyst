"""Stock: series, baselines, model choice, reorder formula and alert rules (no database)."""

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from stock_app.backend import select as model_select
from stock_app.backend.alerts import is_dead_stock, is_stock_out_soon, money_stuck
from stock_app.backend.baselines import ets_forecast, seasonal_naive
from stock_app.backend.features import FeatureBuilder, codes, promo_flags
from stock_app.backend.reorder import (
    Setting,
    SettingRow,
    SettingsResolver,
    compute_reorder,
    velocity_classes,
)
from stock_app.backend.series import SeriesSet, build_series, history_days

START = date(2026, 11, 1)


# ---------- Series ----------


def test_series_refunds_subtract_and_missing_days_are_zero():
    rows = [
        ("b1", "milk", START, 5, 500, 5),
        ("b1", "milk", START, 2, 200, 2),  # two lines on the same day add up
        ("b1", "milk", START + timedelta(days=2), 4, 440, 4),
        ("b1", "milk", START + timedelta(days=2), -1, 0, 0),  # a refund line subtracts
        ("b2", "milk", START + timedelta(days=1), 3, 300, 3),
    ]
    series = build_series(rows, START, START + timedelta(days=3))

    assert series.keys == [("b1", "milk"), ("b2", "milk")]
    assert series.qty[0].tolist() == [7, 0, 3, 0]
    assert series.qty[1].tolist() == [0, 3, 0, 0]
    # Price: average unit price of the day, then forward filled.
    assert series.price[0].tolist() == [100, 100, 110, 110]
    assert np.isnan(series.price[1][0])


def test_more_refunds_than_sales_on_a_day_counts_as_zero():
    rows = [("b1", "tea", START, 1, 10, 1), ("b1", "tea", START, -3, 0, 0)]
    series = build_series(rows, START, START)
    assert series.qty[0].tolist() == [0]


def test_history_days_counts_from_the_first_sale():
    series = SeriesSet(
        [("b", "a"), ("b", "c")],
        None,
        np.array([[0, 0, 1, 0, 2], [1, 0, 0, 0, 0]], dtype=float),
        np.zeros((2, 5)),
    )
    assert history_days(series).tolist() == [3, 5]


# ---------- Baselines ----------


def test_seasonal_naive_repeats_the_same_weekday_last_week():
    history = np.array([9, 9, 9, 9, 9, 9, 9, 1, 2, 3, 4, 5, 6, 7], dtype=float)
    assert seasonal_naive(history, 10).tolist() == [1, 2, 3, 4, 5, 6, 7, 1, 2, 3]


def test_ets_learns_a_weekly_pattern():
    week = np.array([10, 10, 10, 10, 20, 30, 30], dtype=float)
    history = np.tile(week, 8)
    value, _ = ets_forecast(history, 7)
    assert value == pytest.approx(week, abs=1.5)


def test_ets_falls_back_to_seasonal_naive_for_short_history():
    history = np.array([0] * 30 + [5, 1, 2, 3, 4, 5, 6, 7], dtype=float)  # 8 days since first sale
    value, _ = ets_forecast(history, 7)
    assert value.tolist() == seasonal_naive(history, 7).tolist()


def test_promotion_flag_when_price_drops_8_percent():
    price = np.array([[100.0] * 10 + [91.0, 93.0]])
    assert promo_flags(price)[0].tolist()[-2:] == [1.0, 0.0]


def test_features_use_only_earlier_days():
    qty = np.arange(30, dtype=float).reshape(1, 30)
    days = pd.date_range("2026-11-01", periods=30)
    builder = FeatureBuilder(np.ones((1, 30)), days, codes(["A"]), codes(["b"]))
    row = builder.column(qty, 28)[0]
    assert row[0] == 21  # lag 7
    assert row[1] == 14  # lag 14
    assert row[2] == 0  # lag 28
    assert row[3] == pytest.approx(np.mean(range(21, 28)))  # mean of the 7 days before


# ---------- Model choice and confidence ----------


def _series(n_days: int, n: int = 2) -> SeriesSet:
    days = pd.date_range("2026-06-01", periods=n_days)
    rng = np.random.default_rng(1)
    qty = rng.poisson(5, size=(n, n_days)).astype(float)
    return SeriesSet([("b", f"p{i}") for i in range(n)], days, qty, np.ones((n, n_days)), ["A"] * n)


def test_model_choice_picks_the_lower_wape(monkeypatch):
    series = _series(70)
    actual = series.qty[:, -28:]

    def fake_models(series_, end, horizon, models=model_select.MODELS, ets_rows=None):
        ones = np.ones((2, horizon))
        out = {
            # naive is perfect for series 0, LightGBM is perfect for series 1
            "naive": np.vstack([actual[0], actual[1] + 3]),
            "ets": actual + 2,
            "lightgbm": np.vstack([actual[0] + 4, actual[1]]),
        }
        if end != series_.qty.shape[1]:
            return {m: (out[m], ones, ones) for m in models}
        return {m: (ones * 7, ones, ones) for m in models}

    monkeypatch.setattr(model_select, "forecast_models", fake_models)
    result = model_select.run_forecast(series, horizon=30)

    assert result.model == ["naive", "lightgbm"]
    assert result.wape == [0.0, 0.0]
    assert result.metrics["backtest"]["ets"]["wape"] > 0
    assert result.value.shape == (2, 30)


def test_short_history_gives_low_confidence():
    series = _series(70)
    series.qty[0, 0] = 5  # product 1 sold on the first day (70 days of history)
    series.qty[1, :30] = 0  # product 2 started selling 40 days ago (< 8 weeks)
    result = model_select.run_forecast(series, horizon=7)
    assert result.confidence == ["normal", "low"]
    assert set(result.model) <= set(model_select.MODELS)
    assert (result.low <= result.value + 1e-9).all() and (result.value <= result.high + 1e-9).all()


def test_too_little_data_is_not_enough():
    with pytest.raises(model_select.NotEnoughData):
        model_select.run_forecast(_series(20))


def test_less_than_8_weeks_runs_without_backtest():
    result = model_select.run_forecast(_series(40), horizon=7)
    assert result.metrics["wape"] is None
    assert result.confidence == ["low", "low"]


# ---------- Reorder ----------


def test_reorder_worked_example():
    """60 a day, delivery 3 days, safety 2 days (120), stock 120 -> 180 + 120 - 120 = 180."""
    item = compute_reorder([60] * 30, 120, Setting(delivery_days=3, safety_days=2))
    assert item.forecast_during_delivery == 180
    assert item.safety_stock == 120
    assert item.reorder_qty == 180
    assert item.days_of_cover == 2
    assert item.reason == "2 days of stock left, delivery takes 3 days"


def test_reorder_is_never_negative_and_rounds_up():
    assert compute_reorder([1] * 30, 500, Setting(3, 2)).reorder_qty == 0
    assert compute_reorder([1] * 30, 500, Setting(3, 2)).reason == "Enough stock for 500 days"
    assert compute_reorder([0.3] * 30, 0, Setting(3, 2)).reorder_qty == 2  # 0.9 + 0.6 -> 2
    assert compute_reorder([5] * 30, 0, Setting(3, None, 4)).reorder_qty == 19  # fixed safety
    assert compute_reorder([0] * 30, 0, Setting()).reason == "No sales expected soon"
    assert compute_reorder([2] * 30, 0, Setting()).reason.startswith("Out of stock")


def test_most_specific_setting_wins():
    resolver = SettingsResolver(
        [
            SettingRow("store", 5, 1),
            SettingRow("category", 7, 3, category="Dairy"),
            SettingRow("product", 1, None, 10, product_id="milk"),
        ]
    )
    assert resolver.get("milk", "Dairy") == Setting(1, None, 10)
    assert resolver.get("yogurt", "Dairy") == Setting(7, 3, None)
    assert resolver.get("soap", "Home") == Setting(5, 1, None)
    assert SettingsResolver([]).get("x", None) == Setting(3, 2, None)  # store defaults


# ---------- Alerts and velocity ----------


def test_stock_out_rule():
    assert is_stock_out_soon(2.0, 3)
    assert not is_stock_out_soon(3.0, 3)
    assert not is_stock_out_soon(None, 3)  # nothing expected to sell


def test_dead_stock_rule():
    today = date(2026, 11, 30)
    assert is_dead_stock(5, today - timedelta(days=60), today)
    assert not is_dead_stock(5, today - timedelta(days=59), today)
    assert not is_dead_stock(0, None, today)
    assert is_dead_stock(5, None, today)
    assert money_stuck(4, 12.5) == 50
    assert money_stuck(4, None) is None


def test_velocity_top_20_fast_bottom_30_slow():
    classes = velocity_classes({f"p{i}": float(i) for i in range(10)})
    assert [classes[f"p{i}"] for i in (9, 8)] == ["fast", "fast"]
    assert [classes[f"p{i}"] for i in (0, 1, 2)] == ["slow"] * 3
    assert sum(1 for c in classes.values() if c == "middle") == 5
