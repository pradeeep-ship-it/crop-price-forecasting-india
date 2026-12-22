import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from features import build_origin_frame  # noqa: E402


def _toy():
    dates = pd.date_range("2024-01-01", periods=120, freq="D")
    prices = pd.DataFrame({
        "crop": "Potato", "state": "Uttar Pradesh", "district": "Sambhal",
        "market": "Sambhal", "date": dates,
        "modal_price": 1000 + np.arange(120) * 2.0,
    })
    weather = pd.DataFrame({
        "state": "Uttar Pradesh", "district": "Sambhal", "market": "Sambhal",
        "date": pd.date_range("2023-01-01", periods=500, freq="D"),
        "temperature_max_c": 30.0, "temperature_min_c": 15.0,
        "temperature_mean_c": 22.0, "precipitation_mm": 1.0, "rain_mm": 1.0,
        "relative_humidity_percent": 50.0,
    })
    return prices, weather


def test_targets_and_lags_are_leakage_safe():
    prices, weather = _toy()
    frame = build_origin_frame(prices, weather)
    row = frame[frame["date"] == "2024-03-01"].iloc[0]
    # price on 2024-03-01 is index 60 -> 1120; lag_7 is 7 days earlier.
    assert row["price_current"] == 1120
    assert row["price_lag_7"] == 1106
    # target_7 is the observed price 7 days later, not used in features.
    assert row["target_7"] == 1134
    assert row["rain_sum_7d"] == 7.0
    assert row["is_rabi"] == 1


def test_missing_days_limited_forward_fill():
    prices, weather = _toy()
    prices = prices.drop(index=range(50, 70))  # 20-day reporting gap
    frame = build_origin_frame(prices, weather)
    # First origin after the gap: lag_1 uses <=7-day ffill, so it is NaN
    # rather than silently carrying a 20-day-old price.
    after = frame[frame["date"] > "2024-03-10"].iloc[0]
    assert pd.isna(after["price_lag_1"])
