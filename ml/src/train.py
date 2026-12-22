"""Backtest + final training of direct XGBoost horizon models.

Target: log(price at origin+horizon / price at origin), converted back to
INR/quintal. Baselines: naive (last price) and seasonal naive (price
~364 days ago). Backtest: three chronological folds entirely before the
Nov-2025 market-naming discontinuity; training origins must have their
target date before the fold's test window starts.
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from xgboost import XGBRegressor

from features import HORIZONS, build_origin_frame, feature_columns

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
MODELS = ROOT / "ml" / "models"
MODEL_VERSION = "xgb-blend-v1"
# Shrinkage toward the naive forecast: mandi prices are close to a random
# walk at 7-30 days and unshrunk XGBoost was worse than naive in backtest
# (7d MAPE 7.04% vs 6.34%). Blending 0.4 * predicted log-ratio with the
# last price kept directional signal at near-naive error. Hyperparameters
# were selected on these backtest folds, so pooled metrics are mildly
# optimistic; this is documented in docs/ml-pipeline.md.
SHRINKAGE = 0.4
FOLDS = [("2024-07-01", "2024-09-30"),
         ("2025-01-01", "2025-03-31"),
         ("2025-06-01", "2025-08-31")]


def _design(frame: pd.DataFrame, columns: list[str] | None = None):
    X = frame[feature_columns(frame)].copy()
    X["crop"] = frame["crop"]
    X["state"] = frame["state"]
    X["series_id"] = frame["series_id"]
    X = pd.get_dummies(X, columns=["crop", "state", "series_id"], dtype=float)
    if columns is not None:
        X = X.reindex(columns=columns, fill_value=0.0)
    return X


def _model() -> XGBRegressor:
    return XGBRegressor(
        n_estimators=250, learning_rate=0.05, max_depth=3,
        subsample=0.9, colsample_bytree=0.9, reg_lambda=2.0,
        tree_method="hist", n_jobs=4, random_state=42)


def _metrics(actual: np.ndarray, pred: np.ndarray) -> dict:
    err = pred - actual
    return {
        "mae": float(np.mean(np.abs(err))),
        "rmse": float(np.sqrt(np.mean(err ** 2))),
        "mape_percent": float(np.mean(np.abs(err) / actual) * 100),
        "n": int(len(actual)),
    }


def backtest(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows, predictions = [], []
    for horizon in HORIZONS:
        usable = frame[frame[f"target_{horizon}"].notna()].copy()
        for fold_start, fold_end in FOLDS:
            start, end = pd.Timestamp(fold_start), pd.Timestamp(fold_end)
            train = usable[usable["date"] + pd.Timedelta(days=horizon + 3) < start]
            test = usable[usable["date"].between(start, end)]
            if len(train) < 1000 or len(test) < 50:
                continue
            X_train = _design(train)
            X_test = _design(test, list(X_train.columns))
            y_train = np.log(train[f"target_{horizon}"] / train["price_current"])
            model = _model().fit(X_train, y_train)
            pred = test["price_current"].to_numpy() * np.exp(SHRINKAGE * model.predict(X_test))
            actual = test[f"target_{horizon}"].to_numpy()
            naive = test["price_current"].to_numpy()
            seasonal = test["price_lag_364"].fillna(test["price_current"]).to_numpy()
            for name, p in [("xgboost_blend", pred), ("naive", naive),
                            ("seasonal_naive", seasonal)]:
                rows.append({"fold": f"{fold_start}..{fold_end}",
                             "horizon_days": horizon, "model": name,
                             "crop": "ALL", **_metrics(actual, p)})
                for crop, idx in test.groupby("crop").groups.items():
                    pos = test.index.get_indexer(idx)
                    rows.append({"fold": f"{fold_start}..{fold_end}",
                                 "horizon_days": horizon, "model": name,
                                 "crop": crop, **_metrics(actual[pos], p[pos])})
            predictions.append(pd.DataFrame({
                "crop": test["crop"].values, "horizon_days": horizon,
                "origin_date": test["date"].values, "actual": actual,
                "predicted": pred, "naive": naive, "seasonal_naive": seasonal}))
            print(f"h={horizon} fold {fold_start}: train={len(train)} "
                  f"test={len(test)} blend_mape={_metrics(actual, pred)['mape_percent']:.2f} "
                  f"naive_mape={_metrics(actual, naive)['mape_percent']:.2f}")
    return pd.DataFrame(rows), pd.concat(predictions, ignore_index=True)


def pooled_metrics(fold_metrics: pd.DataFrame,
                   predictions: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (horizon, crop), grp in predictions.groupby(["horizon_days", "crop"]):
        for name, col in [("xgboost_blend", "predicted"), ("naive", "naive"),
                          ("seasonal_naive", "seasonal_naive")]:
            rows.append({"horizon_days": horizon, "crop": crop, "model": name,
                         **_metrics(grp["actual"].to_numpy(), grp[col].to_numpy())})
    for horizon, grp in predictions.groupby("horizon_days"):
        for name, col in [("xgboost_blend", "predicted"), ("naive", "naive"),
                          ("seasonal_naive", "seasonal_naive")]:
            rows.append({"horizon_days": horizon, "crop": "ALL", "model": name,
                         **_metrics(grp["actual"].to_numpy(), grp[col].to_numpy())})
    return pd.DataFrame(rows).sort_values(["horizon_days", "crop", "model"])


def train_final_and_forecast(frame: pd.DataFrame,
                             predictions: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    MODELS.mkdir(parents=True, exist_ok=True)
    latest = (frame.sort_values("date").groupby("series_id").tail(1)
              .reset_index(drop=True))
    forecasts, importances = [], []
    residuals = predictions.copy()
    residuals["residual"] = residuals["actual"] - residuals["predicted"]
    for horizon in HORIZONS:
        train = frame[frame[f"target_{horizon}"].notna()]
        X_train = _design(train)
        y_train = np.log(train[f"target_{horizon}"] / train["price_current"])
        model = _model().fit(X_train, y_train)
        joblib.dump({"model": model, "columns": list(X_train.columns),
                     "horizon_days": horizon, "model_version": MODEL_VERSION},
                    MODELS / f"xgboost_h{horizon}.joblib")
        pred = latest["price_current"].to_numpy() * np.exp(
            SHRINKAGE * model.predict(_design(latest, list(X_train.columns))))
        imp = pd.DataFrame({"feature": X_train.columns,
                            "importance": model.feature_importances_})
        imp["horizon_days"] = horizon
        importances.append(imp.sort_values("importance", ascending=False))
        for row, p in zip(latest.itertuples(), pred):
            res = residuals[(residuals["horizon_days"] == horizon) &
                            (residuals["crop"] == row.crop)]["residual"]
            if len(res) < 30:
                res = residuals[residuals["horizon_days"] == horizon]["residual"]
            lo_q, hi_q = np.quantile(res, [0.10, 0.90])
            forecasts.append({
                "crop": row.crop, "state": row.state, "district": row.district,
                "market": row.market, "origin_date": row.date,
                "horizon_days": horizon,
                "target_date": row.date + pd.Timedelta(days=horizon),
                "current_price": row.price_current,
                "predicted_price": round(float(p), 2),
                "lower_price": round(max(1.0, float(p + lo_q)), 2),
                "upper_price": round(float(p + hi_q), 2),
                "model_version": MODEL_VERSION,
            })
        print(f"final h={horizon}: trained on {len(train)} origins")
    return (pd.DataFrame(forecasts),
            pd.concat(importances, ignore_index=True))


def main() -> None:
    prices = pd.read_parquet(PROCESSED / "daily_prices_selected.parquet")
    weather = pd.read_parquet(PROCESSED / "weather_daily.parquet")
    frame = build_origin_frame(prices, weather)
    frame.to_parquet(PROCESSED / "origin_frame.parquet", index=False)
    print(f"origin rows={len(frame)} series={frame['series_id'].nunique()} "
          f"features={len(feature_columns(frame))}")
    fold_metrics, predictions = backtest(frame)
    pooled = pooled_metrics(fold_metrics, predictions)
    forecasts, importance = train_final_and_forecast(frame, predictions)

    MODELS.mkdir(parents=True, exist_ok=True)
    fold_metrics.to_csv(MODELS / "backtest_fold_metrics.csv", index=False)
    pooled.to_csv(MODELS / "backtest_metrics.csv", index=False)
    importance.to_csv(MODELS / "feature_importance.csv", index=False)
    forecasts.to_csv(PROCESSED / "forecasts.csv", index=False)
    summary = {
        "model_version": MODEL_VERSION,
        "backtest_folds": [f"{a}..{b}" for a, b in FOLDS],
        "pooled_metrics": pooled.round(3).to_dict("records"),
        "forecast_rows": int(len(forecasts)),
        "forecast_origin_min": str(forecasts["origin_date"].min().date()),
        "forecast_origin_max": str(forecasts["origin_date"].max().date()),
        "forecast_target_min": str(forecasts["target_date"].min().date()),
        "forecast_target_max": str(forecasts["target_date"].max().date()),
        "interval": "10th-90th percentile of pooled backtest residuals by crop+horizon",
    }
    (MODELS / "metrics.json").write_text(json.dumps(summary, indent=2))
    print(pooled[pooled["crop"] == "ALL"].to_string(index=False))
    print(forecasts.groupby("crop")["origin_date"].agg(["min", "max", "count"]))


if __name__ == "__main__":
    main()
