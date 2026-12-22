"""Request/response schemas for the v1 API."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.services.decision import Perishability, Recommendation


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class HealthResponse(BaseModel):
    status: str
    service: str
    environment: str


class StateOut(ORMModel):
    id: int
    name: str
    code: str | None = None
    name_hi: str | None = None


class CropOut(ORMModel):
    id: int
    name: str
    name_hi: str | None = None
    perishability: str


class MarketOut(ORMModel):
    id: int
    name: str
    name_hi: str | None = None
    state_id: int
    district_id: int | None = None
    latitude: float | None = None
    longitude: float | None = None


class PricePointOut(ORMModel):
    price_date: date
    variety: str | None = None
    grade: str | None = None
    min_price: float | None = None
    max_price: float | None = None
    modal_price: float
    arrivals_quintals: float | None = None
    source: str


class PriceHistoryResponse(BaseModel):
    crop_id: int
    market_id: int
    unit: str = "INR per quintal"
    count: int
    prices: list[PricePointOut]
    # Freshness: latest observed price date for this crop-market series.
    # Onion/potato may reach Dec 2026; wheat/mustard/paddy end Apr 2026
    # in the current snapshot. Never present this as a live feed.
    latest_price_date: date | None = None
    data_as_of: date | None = None


class ForecastPointOut(ORMModel):
    target_date: date
    horizon_days: int
    predicted_price: float
    lower_price: float | None = None
    upper_price: float | None = None
    model_version: str
    generated_at: datetime


class ForecastResponse(BaseModel):
    crop_id: int
    market_id: int
    horizon_days: int
    unit: str = "INR per quintal"
    count: int
    forecasts: list[ForecastPointOut]
    # Forecast origin = latest observed price date the forecast is based
    # on (target_date - horizon). This is the honest "data as of" date;
    # generated_at is only when the model artefact was produced.
    origin_date: date | None = None
    data_as_of: date | None = None
    freshness_note: str = (
        "Forecast is based on the latest available historical snapshot "
        "for this crop-market (see data_as_of), not a live price feed."
    )


class ScoreComponentOut(BaseModel):
    key: str
    score: float | None = None
    max_score: float
    available: bool
    value: float | None = None
    basis: str | None = None


class MarketComparisonOut(BaseModel):
    market_id: int
    market_name: str
    state_id: int
    district_id: int | None = None
    latest_price_date: date
    latest_modal_price: float
    distance_km_from_reference: float | None = None
    # Net fields are only populated from user-supplied transport inputs;
    # the API never invents a transport cost.
    estimated_transport_cost_per_quintal: float | None = None
    estimated_net_price_per_quintal: float | None = None
    estimated_transport_total: float | None = None
    estimated_net_total: float | None = None
    trend_percent_30d: float | None = None
    volatility_cv_90d: float | None = None
    observations_90d: int = 0
    net_mandi_score: float | None = None
    price_basis: str = "headline"  # net | headline
    score_components: list[ScoreComponentOut] = Field(default_factory=list)
    rank: int | None = None


class MarketCompareResponse(BaseModel):
    crop_id: int
    reference_market_id: int
    unit: str = "INR per quintal"
    count: int
    markets: list[MarketComparisonOut]
    quantity_quintals: float | None = None
    transport_cost_per_quintal: float | None = None
    transport_rate_per_quintal_per_km: float | None = None
    note: str = (
        "Headline modal prices only. Compare net realisation after transport "
        "before choosing a market."
    )


class EnvironmentWindowOut(BaseModel):
    days: int
    records: int
    rainfall_total_mm: float | None = None
    rainy_days: int
    heavy_rain_days: int
    average_temperature_mean_c: float | None = None
    average_temperature_max_c: float | None = None
    heat_days_above_40c: int


class EnvironmentImpactResponse(BaseModel):
    crop_id: int
    market_id: int
    status: str  # ok | partial
    latest_weather_date: date | None = None
    windows: list[EnvironmentWindowOut]
    feature_importance: list[dict] = Field(default_factory=list)
    explanation: str


class ClimateComponentOut(BaseModel):
    key: str
    score: float | None = None
    max_score: float
    available: bool
    value: float | None = None
    normal: float | None = None
    unit: str | None = None
    detail_en: str
    detail_hi: str


class ClimateStressResponse(BaseModel):
    crop_id: int
    market_id: int
    status: str  # ok | partial
    score: float | None = None
    band: str | None = None  # low | moderate | high | severe
    window_days: int = 30
    as_of: date | None = None
    season: dict = Field(default_factory=dict)
    components: list[ClimateComponentOut] = Field(default_factory=list)
    recent: dict = Field(default_factory=dict)
    normal: dict = Field(default_factory=dict)
    rainfall_anomaly_percent: float | None = None
    temperature_anomaly_c: float | None = None
    confidence: str = "low"  # low | medium | high
    explanation_en: str
    explanation_hi: str
    method: str


class ModelMetricOut(ORMModel):
    id: int
    model_version: str
    crop_id: int | None = None
    horizon_days: int | None = None
    mae: float | None = None
    rmse: float | None = None
    mape_percent: float | None = None
    sample_size: int | None = None
    evaluated_at: datetime
    notes: str | None = None


class SellHoldRequest(BaseModel):
    # Generous but finite caps: without them inf/huge inputs overflow to
    # non-JSON Infinity in responses, and a near-zero quantity with extreme
    # spoilage underflows remaining quantity to 0 (division by zero).
    quantity_quintals: float = Field(ge=0.01, le=1_000_000, allow_inf_nan=False)
    current_price_per_quintal: float = Field(gt=0, le=10_000_000, allow_inf_nan=False)
    forecast_price_per_quintal: float = Field(gt=0, le=10_000_000, allow_inf_nan=False)
    forecast_lower_per_quintal: float | None = Field(
        default=None, gt=0, le=10_000_000, allow_inf_nan=False)
    forecast_upper_per_quintal: float | None = Field(
        default=None, gt=0, le=10_000_000, allow_inf_nan=False)
    days_to_hold: int = Field(ge=1, le=90)
    storage_cost_per_quintal_per_day: float = Field(
        default=0.0, ge=0, le=1_000_000, allow_inf_nan=False)
    transport_cost_now_total: float = Field(
        default=0.0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    transport_cost_later_total: float | None = Field(
        default=None, ge=0, le=1_000_000_000, allow_inf_nan=False)
    perishability: Perishability = Perishability.MEDIUM
    spoilage_percent_per_day: float | None = Field(
        default=None, ge=0, lt=100, allow_inf_nan=False)

    @model_validator(mode="after")
    def _check_forecast_range(self) -> "SellHoldRequest":
        lower, upper = self.forecast_lower_per_quintal, self.forecast_upper_per_quintal
        if (lower is None) != (upper is None):
            raise ValueError("forecast lower and upper bounds must be supplied together")
        if lower is not None and upper is not None and lower > upper:
            raise ValueError(
                "forecast_lower_per_quintal must not exceed forecast_upper_per_quintal"
            )
        if self.spoilage_percent_per_day is not None:
            remaining_fraction = (
                1 - self.spoilage_percent_per_day / 100
            ) ** self.days_to_hold
            if remaining_fraction < 1e-12:
                raise ValueError(
                    "spoilage_percent_per_day and days_to_hold leave effectively "
                    "no quantity to sell; break-even price is undefined"
                )
        return self


class SellHoldResponse(BaseModel):
    recommendation: Recommendation
    explanation: str
    warnings: list[str]
    quantity_quintals: float
    remaining_quantity_quintals: float
    spoilage_percent_per_day: float
    expected_spoilage_quintals: float
    revenue_sell_now: float
    revenue_hold_expected: float
    revenue_hold_lower: float | None = None
    revenue_hold_upper: float | None = None
    net_gain_expected: float
    net_gain_lower: float | None = None
    net_gain_upper: float | None = None
    net_gain_per_quintal_expected: float
    storage_cost_total: float
    transport_cost_now_total: float
    transport_cost_later_total: float
    break_even_forecast_price_per_quintal: float
    currency: str = "INR"
    disclaimer: str
