"""Ingest processed prices/weather/forecasts/metrics into SQLite.

Uses the backend SQLAlchemy models so the API serves exactly what the ML
pipeline produced. Default DB: backend/crop_forecast.db (the backend's
default DATABASE_URL when run from backend/). Existing rows for the
ingested entities are replaced, so rerunning is idempotent.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import create_engine, delete, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db import models  # noqa: E402,F401  (register tables)
from app.db.models import (  # noqa: E402
    Crop, DailyPrice, DailyWeatherRecord, District, Forecast, Market,
    ModelMetric, State,
)

PROCESSED = ROOT / "data" / "processed"
DEFAULT_DB = ROOT / "backend" / "crop_forecast.db"

STATE_META = {
    "Uttar Pradesh": ("UP", "उत्तर प्रदेश"), "Bihar": ("BR", "बिहार"),
    "Haryana": ("HR", "हरियाणा"), "Punjab": ("PB", "पंजाब"),
}
CROP_META = {  # name_hi, perishability, agmarknet source name
    "Potato": ("आलू", "medium", "Potato"),
    "Onion": ("प्याज़", "medium", "Onion"),
    "Wheat": ("गेहूँ", "low", "Wheat"),
    "Mustard": ("सरसों", "low", "Mustard"),
    "Paddy": ("धान", "low", "Paddy (Dhan)(Common)"),
}


def ingest(db_path: Path = DEFAULT_DB) -> dict:
    prices = pd.read_parquet(PROCESSED / "daily_prices_selected.parquet")
    weather = pd.read_parquet(PROCESSED / "weather_daily.parquet")
    coords = pd.read_csv(PROCESSED / "market_coordinates.csv")
    forecasts = pd.read_csv(PROCESSED / "forecasts.csv",
                            parse_dates=["origin_date", "target_date"])
    metrics = pd.read_csv(ROOT / "ml" / "models" / "backtest_metrics.csv")

    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    counts: dict = {}
    with Session(engine) as db:
        # Replace previously ingested data (idempotent reruns).
        for table in (Forecast, ModelMetric, DailyWeatherRecord, DailyPrice,
                      Market, District, Crop, State):
            db.execute(delete(table))
        db.flush()

        states = {}
        for name, (code, name_hi) in STATE_META.items():
            states[name] = State(name=name, code=code, name_hi=name_hi)
            db.add(states[name])
        crops = {}
        for name, (name_hi, perishability, source) in CROP_META.items():
            crops[name] = Crop(name=name, name_hi=name_hi,
                               perishability=perishability, source_name=source)
            db.add(crops[name])
        db.flush()

        districts, markets = {}, {}
        for c in coords.itertuples():
            dkey = (c.state, c.district)
            if dkey not in districts:
                districts[dkey] = District(
                    state_id=states[c.state].id, name=c.district,
                    latitude=c.latitude, longitude=c.longitude)
                db.add(districts[dkey])
                db.flush()
            markets[(c.state, c.district, c.market)] = Market(
                state_id=states[c.state].id,
                district_id=districts[dkey].id, name=c.market,
                latitude=c.latitude, longitude=c.longitude,
                source_name=c.market)
            db.add(markets[(c.state, c.district, c.market)])
        db.flush()

        price_rows = [{
            "crop_id": crops[r.crop].id,
            "market_id": markets[(r.state, r.district, r.market)].id,
            "price_date": r.date.date(), "variety": None, "grade": None,
            "min_price": None if pd.isna(r.min_price) else float(r.min_price),
            "max_price": None if pd.isna(r.max_price) else float(r.max_price),
            "modal_price": float(r.modal_price),
            "arrivals_quintals": None, "source": r.source,
        } for r in prices.itertuples()]
        db.bulk_insert_mappings(DailyPrice, price_rows)

        weather_rows = [{
            "market_id": markets[(r.state, r.district, r.market)].id,
            "weather_date": r.date.date(),
            "temperature_max_c": _f(r.temperature_max_c),
            "temperature_min_c": _f(r.temperature_min_c),
            "temperature_mean_c": _f(r.temperature_mean_c),
            "precipitation_mm": _f(r.precipitation_mm),
            "rain_mm": _f(r.rain_mm),
            "relative_humidity_percent": _f(r.relative_humidity_percent),
            "kind": "archive", "source": "open-meteo",
        } for r in weather.itertuples()]
        db.bulk_insert_mappings(DailyWeatherRecord, weather_rows)

        now = datetime.now(timezone.utc)
        forecast_rows = [{
            "crop_id": crops[r.crop].id,
            "market_id": markets[(r.state, r.district, r.market)].id,
            "horizon_days": int(r.horizon_days),
            "target_date": r.target_date.date(),
            "predicted_price": float(r.predicted_price),
            "lower_price": float(r.lower_price),
            "upper_price": float(r.upper_price),
            "model_version": r.model_version, "generated_at": now,
        } for r in forecasts.itertuples()]
        db.bulk_insert_mappings(Forecast, forecast_rows)

        metric_rows = []
        for r in metrics.itertuples():
            metric_rows.append({
                "model_version": f"xgb-blend-v1:{r.model}",
                "crop_id": None if r.crop == "ALL" else crops[r.crop].id,
                "horizon_days": int(r.horizon_days),
                "mae": float(r.mae), "rmse": float(r.rmse),
                "mape_percent": float(r.mape_percent),
                "sample_size": int(r.n), "evaluated_at": now,
                "notes": ("Pooled chronological backtest, folds "
                          "2024-07..2024-09, 2025-01..2025-03, "
                          "2025-06..2025-08 (pre-discontinuity)."),
            })
        db.bulk_insert_mappings(ModelMetric, metric_rows)
        db.commit()

        for label, table in [("states", State), ("districts", District),
                             ("markets", Market), ("crops", Crop),
                             ("daily_prices", DailyPrice),
                             ("daily_weather", DailyWeatherRecord),
                             ("forecasts", Forecast),
                             ("model_metrics", ModelMetric)]:
            counts[label] = db.scalar(select(_count(table)))
    counts["db_path"] = str(db_path)
    return counts


def _count(table):
    from sqlalchemy import func
    return func.count(table.id)


def _f(value) -> float | None:
    return None if pd.isna(value) else float(value)


if __name__ == "__main__":
    import json
    print(json.dumps(ingest(), indent=2))
