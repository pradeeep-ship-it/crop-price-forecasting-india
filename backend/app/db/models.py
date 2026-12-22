"""Relational model for mandi prices, weather, forecasts, and metrics.

Prices are stored in rupees per quintal. ``modal_price`` is the primary
forecast target. Weather is attached to a market location (latitude/longitude
on the market row are used to fetch it from Open-Meteo).
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class State(Base):
    __tablename__ = "states"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    code: Mapped[str | None] = mapped_column(String(10), unique=True, nullable=True)
    name_hi: Mapped[str | None] = mapped_column(String(100), nullable=True)

    districts: Mapped[list["District"]] = relationship(back_populates="state")
    markets: Mapped[list["Market"]] = relationship(back_populates="state")


class District(Base):
    __tablename__ = "districts"
    __table_args__ = (UniqueConstraint("state_id", "name", name="uq_district_state_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    state_id: Mapped[int] = mapped_column(ForeignKey("states.id"), index=True)
    name: Mapped[str] = mapped_column(String(120), index=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)

    state: Mapped[State] = relationship(back_populates="districts")
    markets: Mapped[list["Market"]] = relationship(back_populates="district")


class Market(Base):
    __tablename__ = "markets"
    __table_args__ = (
        UniqueConstraint("state_id", "district_id", "name", name="uq_market_location_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    state_id: Mapped[int] = mapped_column(ForeignKey("states.id"), index=True)
    district_id: Mapped[int | None] = mapped_column(
        ForeignKey("districts.id"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(200), index=True)
    name_hi: Mapped[str | None] = mapped_column(String(200), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Name as it appears in the upstream source, for ingestion matching.
    source_name: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)

    state: Mapped[State] = relationship(back_populates="markets")
    district: Mapped[District | None] = relationship(back_populates="markets")
    daily_prices: Mapped[list["DailyPrice"]] = relationship(back_populates="market")
    daily_weather: Mapped[list["DailyWeatherRecord"]] = relationship(back_populates="market")


class Crop(Base):
    __tablename__ = "crops"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    name_hi: Mapped[str | None] = mapped_column(String(120), nullable=True)
    # Commodity name as it appears in Agmarknet, e.g. "Paddy(Dhan)(Common)".
    source_name: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    # low | medium | high — drives default spoilage assumptions.
    perishability: Mapped[str] = mapped_column(String(20), default="medium")

    daily_prices: Mapped[list["DailyPrice"]] = relationship(back_populates="crop")


class DailyPrice(Base):
    __tablename__ = "daily_prices"
    __table_args__ = (
        UniqueConstraint(
            "crop_id", "market_id", "price_date", "variety", "grade",
            name="uq_daily_price_crop_market_date_variety_grade",
        ),
        CheckConstraint("modal_price >= 0", name="ck_daily_price_modal_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"), index=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), index=True)
    price_date: Mapped[date] = mapped_column(Date, index=True)
    variety: Mapped[str | None] = mapped_column(String(120), nullable=True)
    grade: Mapped[str | None] = mapped_column(String(80), nullable=True)
    min_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    modal_price: Mapped[float] = mapped_column(Float)
    arrivals_quintals: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(80), default="agmarknet")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    crop: Mapped[Crop] = relationship(back_populates="daily_prices")
    market: Mapped[Market] = relationship(back_populates="daily_prices")


class DailyWeatherRecord(Base):
    __tablename__ = "daily_weather"
    __table_args__ = (
        UniqueConstraint("market_id", "weather_date", "source", name="uq_daily_weather_market_date_source"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), index=True)
    weather_date: Mapped[date] = mapped_column(Date, index=True)
    temperature_max_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    temperature_min_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    temperature_mean_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    precipitation_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    rain_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    relative_humidity_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    # archive (observed/reanalysis) | forecast
    kind: Mapped[str] = mapped_column(String(20), default="archive")
    source: Mapped[str] = mapped_column(String(80), default="open-meteo")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    market: Mapped[Market] = relationship(back_populates="daily_weather")


class Forecast(Base):
    __tablename__ = "forecasts"
    __table_args__ = (
        UniqueConstraint(
            "crop_id", "market_id", "horizon_days", "target_date", "model_version",
            name="uq_forecast_crop_market_horizon_target_model",
        ),
        CheckConstraint("horizon_days IN (7, 14, 30)", name="ck_forecast_horizon"),
        CheckConstraint(
            "lower_price IS NULL OR upper_price IS NULL OR lower_price <= upper_price",
            name="ck_forecast_range_order",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"), index=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), index=True)
    horizon_days: Mapped[int] = mapped_column(Integer, index=True)
    target_date: Mapped[date] = mapped_column(Date, index=True)
    predicted_price: Mapped[float] = mapped_column(Float)
    lower_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    upper_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_version: Mapped[str] = mapped_column(String(80), index=True)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )


class ModelMetric(Base):
    __tablename__ = "model_metrics"

    id: Mapped[int] = mapped_column(primary_key=True)
    model_version: Mapped[str] = mapped_column(String(80), index=True)
    crop_id: Mapped[int | None] = mapped_column(
        ForeignKey("crops.id"), nullable=True, index=True
    )
    horizon_days: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    rmse: Mapped[float | None] = mapped_column(Float, nullable=True)
    mape_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    sample_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
