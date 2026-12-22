"""Price history, forecasts, market comparison, environment, metrics."""

from __future__ import annotations

import math
from datetime import date, timedelta
from enum import IntEnum

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.common import not_available, not_found
from app.db.models import (
    Crop,
    DailyPrice,
    DailyWeatherRecord,
    Forecast,
    Market,
    ModelMetric,
)
from app.db.session import get_db
from app.schemas.api import (
    ClimateStressResponse,
    EnvironmentImpactResponse,
    EnvironmentWindowOut,
    ForecastResponse,
    MarketCompareResponse,
    MarketComparisonOut,
    ModelMetricOut,
    PriceHistoryResponse,
)
from app.services.climate import WeatherDay, baseline_windows, climate_stress_index
from app.services.mandi import score_markets, trend_and_volatility

router = APIRouter(tags=["market-data"])


class HorizonDays(IntEnum):
    SEVEN = 7
    FOURTEEN = 14
    THIRTY = 30


def _require_crop_market(db: Session, crop_id: int, market_id: int) -> tuple[Crop, Market]:
    crop = db.get(Crop, crop_id)
    if crop is None:
        raise not_found("crop")
    market = db.get(Market, market_id)
    if market is None:
        raise not_found("market")
    return crop, market


@router.get("/prices/history", response_model=PriceHistoryResponse)
def price_history(
    crop_id: int = Query(gt=0),
    market_id: int = Query(gt=0),
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = Query(default=365, ge=1, le=2000),
    db: Session = Depends(get_db),
) -> PriceHistoryResponse:
    _require_crop_market(db, crop_id, market_id)
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "invalid_date_range",
                "message": "start_date must not be after end_date",
            },
        )
    stmt = (
        select(DailyPrice)
        .where(DailyPrice.crop_id == crop_id, DailyPrice.market_id == market_id)
        .order_by(DailyPrice.price_date.desc())
        .limit(limit)
    )
    if start_date:
        stmt = stmt.where(DailyPrice.price_date >= start_date)
    if end_date:
        stmt = stmt.where(DailyPrice.price_date <= end_date)
    rows = list(reversed(list(db.scalars(stmt))))
    latest = db.scalar(
        select(func.max(DailyPrice.price_date)).where(
            DailyPrice.crop_id == crop_id, DailyPrice.market_id == market_id
        )
    )
    return PriceHistoryResponse(
        crop_id=crop_id, market_id=market_id, count=len(rows), prices=rows,
        latest_price_date=latest, data_as_of=latest,
    )


@router.get("/forecast", response_model=ForecastResponse)
def forecast(
    crop_id: int = Query(gt=0),
    market_id: int = Query(gt=0),
    horizon_days: HorizonDays = HorizonDays.SEVEN,
    db: Session = Depends(get_db),
) -> ForecastResponse:
    _require_crop_market(db, crop_id, market_id)
    latest_generated = db.scalar(
        select(func.max(Forecast.generated_at)).where(
            Forecast.crop_id == crop_id,
            Forecast.market_id == market_id,
            Forecast.horizon_days == horizon_days,
        )
    )
    if latest_generated is None:
        raise not_available(
            "forecast_not_available",
            "No forecast has been generated for this crop, market, and horizon yet.",
        )
    rows = list(
        db.scalars(
            select(Forecast)
            .where(
                Forecast.crop_id == crop_id,
                Forecast.market_id == market_id,
                Forecast.horizon_days == horizon_days,
                Forecast.generated_at == latest_generated,
            )
            .order_by(Forecast.target_date)
        )
    )
    origin = rows[0].target_date - timedelta(days=int(horizon_days)) if rows else None
    return ForecastResponse(
        crop_id=crop_id,
        market_id=market_id,
        horizon_days=int(horizon_days),
        count=len(rows),
        forecasts=rows,
        origin_date=origin,
        data_as_of=origin,
    )


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return round(2 * radius * math.asin(math.sqrt(a)), 1)


@router.get("/markets/compare", response_model=MarketCompareResponse)
def compare_markets(
    crop_id: int = Query(gt=0),
    market_id: int = Query(gt=0),
    same_state_only: bool = True,
    limit: int = Query(default=20, ge=1, le=100),
    # Finite caps keep inf/huge transport inputs from overflowing totals
    # into non-JSON Infinity (see SellHoldRequest for the same rationale).
    quantity_quintals: float | None = Query(
        default=None, gt=0, le=1_000_000, allow_inf_nan=False),
    transport_cost_per_quintal: float | None = Query(
        default=None, ge=0, le=10_000_000, allow_inf_nan=False),
    transport_rate_per_quintal_per_km: float | None = Query(
        default=None, ge=0, le=100_000, allow_inf_nan=False),
    db: Session = Depends(get_db),
) -> MarketCompareResponse:
    """Rank markets by Net Mandi Score / estimated net price.

    Transport is never invented: net price is computed only when the user
    supplies a flat per-quintal cost and/or a per-quintal-per-km rate
    (applied to straight-line distance from the reference market).
    """
    _, reference = _require_crop_market(db, crop_id, market_id)

    latest_per_market = (
        select(
            DailyPrice.market_id.label("market_id"),
            func.max(DailyPrice.price_date).label("latest_date"),
        )
        .where(DailyPrice.crop_id == crop_id)
        .group_by(DailyPrice.market_id)
        .subquery()
    )
    stmt = (
        select(DailyPrice, Market)
        .join(
            latest_per_market,
            (DailyPrice.market_id == latest_per_market.c.market_id)
            & (DailyPrice.price_date == latest_per_market.c.latest_date),
        )
        .join(Market, Market.id == DailyPrice.market_id)
        .where(DailyPrice.crop_id == crop_id)
    )
    if same_state_only:
        stmt = stmt.where(Market.state_id == reference.state_id)

    latest_rows: list[tuple[DailyPrice, Market]] = []
    seen: set[int] = set()
    for price, market in db.execute(stmt):
        if market.id in seen:  # multiple varieties on the latest date
            continue
        seen.add(market.id)
        latest_rows.append((price, market))

    # History for trend/volatility: 120 days before the newest latest date
    # covers the 90-day volatility window and the ~30-day trend anchor for
    # every compared market.
    histories: dict[int, list[tuple[date, float]]] = {}
    if latest_rows:
        newest = max(price.price_date for price, _ in latest_rows)
        hist_stmt = select(DailyPrice).where(
            DailyPrice.crop_id == crop_id,
            DailyPrice.market_id.in_([m.id for _, m in latest_rows]),
            DailyPrice.price_date >= newest - timedelta(days=150),
        )
        for row in db.scalars(hist_stmt):
            histories.setdefault(row.market_id, []).append(
                (row.price_date, row.modal_price))

    transport_supplied = (
        transport_cost_per_quintal is not None
        or transport_rate_per_quintal_per_km is not None
    )
    rows: list[dict] = []
    for price, market in latest_rows:
        distance = None
        if None not in (reference.latitude, reference.longitude,
                        market.latitude, market.longitude):
            distance = _haversine_km(
                reference.latitude, reference.longitude,
                market.latitude, market.longitude)
        transport_per_quintal = None
        if transport_supplied and (
                transport_rate_per_quintal_per_km is None or distance is not None):
            transport_per_quintal = round(
                (transport_cost_per_quintal or 0)
                + (transport_rate_per_quintal_per_km or 0) * (distance or 0), 2)
        net_price = (
            round(price.modal_price - transport_per_quintal, 2)
            if transport_per_quintal is not None else None)
        trend, cv, obs = trend_and_volatility(
            histories.get(market.id, []), price.price_date, price.modal_price)
        rows.append({
            "market_id": market.id,
            "market_name": market.name,
            "state_id": market.state_id,
            "district_id": market.district_id,
            "latest_price_date": price.price_date,
            "latest_modal_price": price.modal_price,
            "distance_km_from_reference": distance,
            "estimated_transport_cost_per_quintal": transport_per_quintal,
            "estimated_net_price_per_quintal": net_price,
            "estimated_transport_total": (
                round(transport_per_quintal * quantity_quintals, 2)
                if transport_per_quintal is not None and quantity_quintals
                else None),
            "estimated_net_total": (
                round(net_price * quantity_quintals, 2)
                if net_price is not None and quantity_quintals else None),
            "trend_percent_30d": trend,
            "volatility_cv_90d": cv,
            "observations_90d": obs,
        })

    rows = score_markets(rows)[:limit]
    if transport_supplied:
        note = (
            "Ranked by estimated net price using your transport inputs "
            "(straight-line distance). Net Mandi Score also weighs distance, "
            "data freshness, 30-day trend and 90-day price stability. Confirm "
            "the live rate and actual transport quote before travelling."
        )
    else:
        note = (
            "No transport cost supplied, so no net price is estimated. "
            "Ranking uses the Net Mandi Score on headline modal price, "
            "distance, data freshness, 30-day trend and 90-day stability. "
            "Add your transport cost to rank by estimated net price."
        )
    return MarketCompareResponse(
        crop_id=crop_id,
        reference_market_id=market_id,
        count=len(rows),
        markets=[MarketComparisonOut(**row) for row in rows],
        quantity_quintals=quantity_quintals,
        transport_cost_per_quintal=transport_cost_per_quintal,
        transport_rate_per_quintal_per_km=transport_rate_per_quintal_per_km,
        note=note,
    )


@router.get("/environment/impact", response_model=EnvironmentImpactResponse)
def environment_impact(
    crop_id: int = Query(gt=0),
    market_id: int = Query(gt=0),
    db: Session = Depends(get_db),
) -> EnvironmentImpactResponse:
    _require_crop_market(db, crop_id, market_id)
    latest_weather = db.scalar(
        select(func.max(DailyWeatherRecord.weather_date)).where(
            DailyWeatherRecord.market_id == market_id,
            DailyWeatherRecord.kind == "archive",
        )
    )
    # Align environmental context with the forecast origin (latest observed
    # price for this crop-market) so Apr-2026 crops do not show Dec-2026
    # weather as if it explained their forecast.
    latest_price = db.scalar(
        select(func.max(DailyPrice.price_date)).where(
            DailyPrice.crop_id == crop_id, DailyPrice.market_id == market_id
        )
    )
    latest = min(latest_weather, latest_price) if (
        latest_weather and latest_price) else latest_weather
    if latest is None:
        raise not_available(
            "weather_not_available",
            "No weather records have been ingested for this market yet.",
        )

    windows: list[EnvironmentWindowOut] = []
    for days in (7, 30, 90):
        rows = list(
            db.scalars(
                select(DailyWeatherRecord).where(
                    DailyWeatherRecord.market_id == market_id,
                    DailyWeatherRecord.kind == "archive",
                    DailyWeatherRecord.weather_date > latest - timedelta(days=days),
                    DailyWeatherRecord.weather_date <= latest,
                )
            )
        )
        rainfall = [r.rain_mm if r.rain_mm is not None else r.precipitation_mm for r in rows]
        rainfall_values = [value for value in rainfall if value is not None]
        mean_temps = [r.temperature_mean_c for r in rows if r.temperature_mean_c is not None]
        max_temps = [r.temperature_max_c for r in rows if r.temperature_max_c is not None]
        windows.append(
            EnvironmentWindowOut(
                days=days,
                records=len(rows),
                rainfall_total_mm=round(sum(rainfall_values), 1) if rainfall_values else None,
                rainy_days=sum(1 for value in rainfall_values if value >= 1.0),
                heavy_rain_days=sum(1 for value in rainfall_values if value >= 64.5),
                average_temperature_mean_c=(
                    round(sum(mean_temps) / len(mean_temps), 1) if mean_temps else None
                ),
                average_temperature_max_c=(
                    round(sum(max_temps) / len(max_temps), 1) if max_temps else None
                ),
                heat_days_above_40c=sum(1 for value in max_temps if value > 40),
            )
        )

    return EnvironmentImpactResponse(
        crop_id=crop_id,
        market_id=market_id,
        status="partial",
        latest_weather_date=latest,
        windows=windows,
        feature_importance=[],
        explanation=(
            "Recent rainfall and temperature context for this market. Weather "
            "affects prices mainly through expected supply, crop damage, "
            "arrivals, and transport disruption, often with a lag. "
            "Correlation alone is not proof of causation."
        ),
    )


@router.get("/environment/climate-stress", response_model=ClimateStressResponse)
def climate_stress(
    crop_id: int = Query(gt=0),
    market_id: int = Query(gt=0),
    window_days: int = Query(default=30, ge=7, le=90),
    db: Session = Depends(get_db),
) -> ClimateStressResponse:
    """Descriptive Climate Stress Index (see app.services.climate).

    Aligned to the crop-market's latest observed price date, like the
    environment endpoint, so stale series do not show newer weather.
    """
    _require_crop_market(db, crop_id, market_id)
    latest_weather = db.scalar(
        select(func.max(DailyWeatherRecord.weather_date)).where(
            DailyWeatherRecord.market_id == market_id,
            DailyWeatherRecord.kind == "archive",
        )
    )
    latest_price = db.scalar(
        select(func.max(DailyPrice.price_date)).where(
            DailyPrice.crop_id == crop_id, DailyPrice.market_id == market_id
        )
    )
    latest = min(latest_weather, latest_price) if (
        latest_weather and latest_price) else latest_weather
    if latest is None:
        raise not_available(
            "weather_not_available",
            "No weather records have been ingested for this market yet.",
        )
    records = list(
        db.scalars(
            select(DailyWeatherRecord)
            .where(
                DailyWeatherRecord.market_id == market_id,
                DailyWeatherRecord.kind == "archive",
                DailyWeatherRecord.weather_date <= latest,
            )
            .order_by(DailyWeatherRecord.weather_date)
        )
    )
    days = [
        WeatherDay(
            day=r.weather_date,
            temperature_max_c=r.temperature_max_c,
            temperature_mean_c=r.temperature_mean_c,
            rain_mm=r.rain_mm if r.rain_mm is not None else r.precipitation_mm,
        )
        for r in records
    ]
    recent = [d for d in days
              if latest - timedelta(days=window_days) < d.day <= latest]
    if not recent:
        raise not_available(
            "weather_not_available",
            "No weather records in the requested window for this market.",
        )
    baseline = baseline_windows(days, latest, window_days=window_days)
    result = climate_stress_index(recent, baseline, latest, window_days=window_days)
    return ClimateStressResponse(crop_id=crop_id, market_id=market_id, **result)


@router.get("/model/metrics", response_model=list[ModelMetricOut], tags=["model"])
def model_metrics(
    crop_id: int | None = Query(default=None, gt=0),
    horizon_days: HorizonDays | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[ModelMetric]:
    stmt = select(ModelMetric).order_by(ModelMetric.evaluated_at.desc()).limit(limit)
    if crop_id is not None:
        stmt = stmt.where(ModelMetric.crop_id == crop_id)
    if horizon_days is not None:
        stmt = stmt.where(ModelMetric.horizon_days == horizon_days)
    rows = list(db.scalars(stmt))
    # Production model first, baselines after (frontend shows the first row).
    rows.sort(key=lambda r: (not r.model_version.endswith("xgboost_blend"),
                             r.model_version))
    return rows
