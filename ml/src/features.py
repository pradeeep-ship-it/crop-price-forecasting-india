"""Leakage-safe feature engineering for direct horizon forecasting.

One row = one forecast origin (a date with an observed modal price for a
crop-market series). Features use only data available on/before the origin:
lagged/rolling prices, calendar/season, and weather windows ending at or
before the origin. Weather normals are computed from 2020-2023 only, so no
backtest period leaks into anomaly features.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SERIES_KEYS = ["crop", "state", "district", "market"]
HORIZONS = (7, 14, 30)
FFILL_LIMIT_DAYS = 7  # prices carried forward at most a week for lags


def season_flags(dates: pd.Series) -> pd.DataFrame:
    month = dates.dt.month
    return pd.DataFrame({
        "month": month,
        "weekofyear": dates.dt.isocalendar().week.astype(int),
        "dayofyear_sin": np.sin(2 * np.pi * dates.dt.day_of_year / 365.25),
        "dayofyear_cos": np.cos(2 * np.pi * dates.dt.day_of_year / 365.25),
        "month_sin": np.sin(2 * np.pi * month / 12),
        "month_cos": np.cos(2 * np.pi * month / 12),
        # Indian crop seasons (approx.): Kharif Jun-Oct, Rabi Nov-Apr, Zaid Mar-Jun
        "is_kharif": month.isin([6, 7, 8, 9, 10]).astype(int),
        "is_rabi": month.isin([11, 12, 1, 2, 3, 4]).astype(int),
        "is_zaid": month.isin([3, 4, 5, 6]).astype(int),
        "is_monsoon": month.isin([6, 7, 8, 9]).astype(int),
        "is_summer": month.isin([3, 4, 5, 6]).astype(int),
        "is_winter": month.isin([11, 12, 1, 2]).astype(int),
        "year": dates.dt.year,
    }, index=dates.index)


def _weather_features(weather: pd.DataFrame) -> pd.DataFrame:
    """Rolling/lagged weather per market; windows end on the row's date."""
    w = weather.sort_values(["state", "district", "market", "date"]).copy()
    w["rain"] = w["rain_mm"].fillna(w["precipitation_mm"])
    normals_src = w[w["date"].dt.year.between(2020, 2023)].copy()
    normals_src["doy"] = normals_src["date"].dt.day_of_year
    # Smoothed day-of-year normals: group by 10-day bins, 2020-2023 only.
    normals_src["doy_bin"] = (normals_src["doy"] - 1) // 10
    normals = (normals_src.groupby(["state", "district", "market", "doy_bin"])
               .agg(normal_temp_mean=("temperature_mean_c", "mean"),
                    normal_rain_daily=("rain", "mean")).reset_index())
    w["doy_bin"] = (w["date"].dt.day_of_year - 1) // 10
    w = w.merge(normals, on=["state", "district", "market", "doy_bin"], how="left")
    w["temp_anomaly_c"] = w["temperature_mean_c"] - w["normal_temp_mean"]
    w["rain_anomaly_mm"] = w["rain"] - w["normal_rain_daily"]

    out = []
    for _, grp in w.groupby(["state", "district", "market"], sort=False):
        g = grp.set_index("date").sort_index()
        full = pd.date_range(g.index.min(), g.index.max(), freq="D")
        g = g.reindex(full)
        for col in ["state", "district", "market"]:
            g[col] = g[col].ffill().bfill()
        feats = pd.DataFrame(index=g.index)
        for window in (7, 30, 90):
            feats[f"rain_sum_{window}d"] = g["rain"].rolling(window, min_periods=1).sum()
            feats[f"rainy_days_{window}d"] = (g["rain"] >= 1).rolling(window, min_periods=1).sum()
            feats[f"heavy_rain_days_{window}d"] = (g["rain"] >= 64.5).rolling(window, min_periods=1).sum()
            feats[f"temp_mean_{window}d"] = g["temperature_mean_c"].rolling(window, min_periods=1).mean()
            feats[f"temp_max_mean_{window}d"] = g["temperature_max_c"].rolling(window, min_periods=1).mean()
            feats[f"heat_days_{window}d"] = (g["temperature_max_c"] > 40).rolling(window, min_periods=1).sum()
            feats[f"humidity_mean_{window}d"] = g["relative_humidity_percent"].rolling(window, min_periods=1).mean()
            feats[f"temp_anomaly_{window}d"] = g["temp_anomaly_c"].rolling(window, min_periods=1).mean()
            feats[f"rain_anomaly_{window}d"] = g["rain_anomaly_mm"].rolling(window, min_periods=1).sum()
        # Lagged weather: growing-season conditions 30/90 days ago.
        for lag in (30, 90):
            feats[f"rain_sum_30d_lag{lag}"] = feats["rain_sum_30d"].shift(lag)
            feats[f"temp_mean_30d_lag{lag}"] = feats["temp_mean_30d"].shift(lag)
        feats["temp_max_c"] = g["temperature_max_c"]
        feats["temp_min_c"] = g["temperature_min_c"]
        for col in ["state", "district", "market"]:
            feats[col] = g[col]
        out.append(feats.reset_index().rename(columns={"index": "date"}))
    return pd.concat(out, ignore_index=True)


def build_origin_frame(prices: pd.DataFrame, weather: pd.DataFrame) -> pd.DataFrame:
    """Origin rows with features + observed targets for each horizon.

    Target for horizon h = first observed price in [origin+h, origin+h+3]
    (mandis do not report every day); the actual gap is recorded. Origins
    are observed-price dates only.
    """
    wfeat = _weather_features(weather)
    frames = []
    for keys, grp in prices.groupby(SERIES_KEYS, sort=False):
        g = grp.sort_values("date").set_index("date")
        full = pd.date_range(g.index.min(), g.index.max(), freq="D")
        daily = pd.DataFrame(index=full)
        daily["price_observed"] = g["modal_price"].reindex(full)
        daily["observed"] = daily["price_observed"].notna().astype(int)
        daily["price_ffill"] = daily["price_observed"].ffill(limit=FFILL_LIMIT_DAYS)
        last_obs = pd.Series(daily.index, index=daily.index).where(
            daily["observed"] == 1).ffill()
        daily["days_since_obs"] = (pd.Series(daily.index, index=daily.index) - last_obs).dt.days

        f = pd.DataFrame(index=daily.index)
        f["price_current"] = daily["price_observed"]
        for lag in (1, 7, 14, 30, 90, 364):
            f[f"price_lag_{lag}"] = daily["price_ffill"].shift(lag)
        for window in (7, 14, 30, 90):
            roll = daily["price_ffill"].shift(1).rolling(window, min_periods=3)
            f[f"price_roll_mean_{window}"] = roll.mean()
            f[f"price_roll_std_{window}"] = roll.std()
        for lag in (7, 14, 30, 90):
            f[f"pct_change_{lag}d"] = (
                daily["price_observed"] / daily["price_ffill"].shift(lag) - 1)
        f["price_vs_roll30"] = f["price_current"] / f["price_roll_mean_30"] - 1
        # Scale-free ratios: absolute price levels differ 5x across crops and
        # made the trees overfit levels instead of movement (backtest v1
        # was worse than naive at 7/14 days). Ratios generalise across crops.
        for lag in (1, 7, 14, 30, 90, 364):
            f[f"lag{lag}_vs_current"] = f[f"price_lag_{lag}"] / f["price_current"] - 1
        for window in (7, 14, 30, 90):
            f[f"roll_mean_{window}_vs_current"] = (
                f[f"price_roll_mean_{window}"] / f["price_current"] - 1)
            f[f"roll_cv_{window}"] = (
                f[f"price_roll_std_{window}"] / f[f"price_roll_mean_{window}"])
        f["observed_share_30d"] = daily["observed"].rolling(30, min_periods=1).mean()
        f["days_since_prev_obs"] = daily["days_since_obs"].shift(1)

        origins = f[daily["observed"] == 1].copy()
        origins["date"] = origins.index
        for horizon in HORIZONS:
            target, gap = [], []
            observed = daily["price_observed"]
            for origin in origins.index:
                window = observed.loc[origin + pd.Timedelta(days=horizon):
                                       origin + pd.Timedelta(days=horizon + 3)]
                window = window.dropna()
                if len(window):
                    target.append(window.iloc[0])
                    gap.append((window.index[0] - origin).days)
                else:
                    target.append(np.nan)
                    gap.append(np.nan)
            origins[f"target_{horizon}"] = target
            origins[f"target_gap_{horizon}"] = gap
        for col, val in zip(SERIES_KEYS, keys):
            origins[col] = val
        frames.append(origins.reset_index(drop=True))

    frame = pd.concat(frames, ignore_index=True)
    frame = frame.merge(wfeat, on=["state", "district", "market", "date"], how="left")
    frame = pd.concat([frame, season_flags(frame["date"])], axis=1)
    frame["series_id"] = (frame["crop"] + "|" + frame["state"] + "|" +
                          frame["district"] + "|" + frame["market"])
    return frame.sort_values(["series_id", "date"]).reset_index(drop=True)


META_COLUMNS = SERIES_KEYS + ["date", "series_id"] + \
    [f"target_{h}" for h in HORIZONS] + [f"target_gap_{h}" for h in HORIZONS]


_ABSOLUTE_PRICE_COLUMNS = (
    ["price_current"] + [f"price_lag_{lag}" for lag in (1, 7, 14, 30, 90, 364)]
    + [f"price_roll_mean_{w}" for w in (7, 14, 30, 90)]
    + [f"price_roll_std_{w}" for w in (7, 14, 30, 90)])


def feature_columns(frame: pd.DataFrame) -> list[str]:
    """Model features: scale-free ratios, weather, season (no price levels)."""
    return [c for c in frame.columns
            if c not in META_COLUMNS and c not in _ABSOLUTE_PRICE_COLUMNS]
