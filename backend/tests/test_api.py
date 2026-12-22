"""API tests against an in-memory SQLite database with seeded rows.

Seeded values exist only inside the test database; the application itself
never fabricates prices or forecasts.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.base import Base
from app.db.models import (
    Crop,
    DailyPrice,
    DailyWeatherRecord,
    Forecast,
    Market,
    ModelMetric,
    State,
)
from app.db.session import get_db
from app.main import create_app


@pytest.fixture()
def client() -> TestClient:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, expire_on_commit=False)

    with testing_session() as db:
        state = State(name="Uttar Pradesh", code="UP")
        crop = Crop(name="Potato", perishability="medium")
        market = Market(name="Agra", state=state, latitude=27.1767, longitude=78.0081)
        other = Market(name="Aligarh", state=state, latitude=27.8974, longitude=78.0880)
        db.add_all([state, crop, market, other])
        db.flush()
        db.add_all(
            [
                DailyPrice(
                    crop_id=crop.id, market_id=market.id,
                    price_date=date(2026, 12, 20), modal_price=1200,
                    min_price=1100, max_price=1300,
                ),
                DailyPrice(
                    crop_id=crop.id, market_id=other.id,
                    price_date=date(2026, 12, 20), modal_price=1350,
                ),
                DailyWeatherRecord(
                    market_id=market.id, weather_date=date(2026, 12, 20),
                    temperature_max_c=24.0, temperature_min_c=10.0,
                    temperature_mean_c=17.0, precipitation_mm=5.0, rain_mm=5.0,
                ),
                Forecast(
                    crop_id=crop.id, market_id=market.id, horizon_days=7,
                    target_date=date(2026, 12, 27), predicted_price=1320,
                    lower_price=1240, upper_price=1410, model_version="test-v1",
                    generated_at=datetime(2026, 12, 21, tzinfo=timezone.utc),
                ),
                ModelMetric(
                    model_version="test-v1", crop_id=crop.id, horizon_days=7,
                    mae=42.0, rmse=58.0, mape_percent=3.5, sample_size=100,
                ),
            ]
        )
        db.commit()

    app = create_app(Settings(environment="test"))

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_catalog_and_history(client: TestClient) -> None:
    assert client.get("/api/v1/states").json()[0]["name"] == "Uttar Pradesh"
    assert client.get("/api/v1/crops").json()[0]["name"] == "Potato"
    markets = client.get("/api/v1/markets", params={"crop_id": 1}).json()
    assert {m["name"] for m in markets} == {"Agra", "Aligarh"}

    history = client.get(
        "/api/v1/prices/history", params={"crop_id": 1, "market_id": 1}
    ).json()
    assert history["count"] == 1
    assert history["prices"][0]["modal_price"] == 1200


def test_forecast_and_honest_501(client: TestClient) -> None:
    ok = client.get(
        "/api/v1/forecast",
        params={"crop_id": 1, "market_id": 1, "horizon_days": 7},
    )
    assert ok.status_code == 200
    assert ok.json()["forecasts"][0]["predicted_price"] == 1320

    missing = client.get(
        "/api/v1/forecast",
        params={"crop_id": 1, "market_id": 1, "horizon_days": 30},
    )
    assert missing.status_code == 501
    assert missing.json()["detail"]["code"] == "forecast_not_available"

    invalid_horizon = client.get(
        "/api/v1/forecast",
        params={"crop_id": 1, "market_id": 1, "horizon_days": 10},
    )
    assert invalid_horizon.status_code == 422


def test_compare_environment_metrics(client: TestClient) -> None:
    compare = client.get(
        "/api/v1/markets/compare", params={"crop_id": 1, "market_id": 1}
    ).json()
    assert compare["count"] == 2
    # Ranked by Net Mandi Score: reference market Agra wins on distance
    # despite Aligarh's higher headline price.
    assert compare["markets"][0]["market_name"] == "Agra"
    aligarh = next(m for m in compare["markets"] if m["market_name"] == "Aligarh")
    assert aligarh["latest_modal_price"] == 1350
    assert aligarh["distance_km_from_reference"] > 0

    environment = client.get(
        "/api/v1/environment/impact", params={"crop_id": 1, "market_id": 1}
    )
    assert environment.status_code == 200
    body = environment.json()
    assert body["status"] == "partial"
    assert body["windows"][0]["rainfall_total_mm"] == 5.0
    assert body["feature_importance"] == []

    metrics = client.get("/api/v1/model/metrics", params={"horizon_days": 7}).json()
    assert metrics[0]["mae"] == 42.0


def test_compare_net_score_and_climate_stress(client: TestClient) -> None:
    # No transport supplied: net must not be invented.
    plain = client.get(
        "/api/v1/markets/compare", params={"crop_id": 1, "market_id": 1}
    ).json()
    assert all(m["estimated_net_price_per_quintal"] is None
               for m in plain["markets"])
    assert all(m["price_basis"] == "headline" for m in plain["markets"])
    assert all(m["net_mandi_score"] is not None for m in plain["markets"])
    assert "No transport cost supplied" in plain["note"]

    # User transport: flat per quintal + per-quintal-per-km, with quantity.
    net = client.get(
        "/api/v1/markets/compare",
        params={"crop_id": 1, "market_id": 1, "quantity_quintals": 20,
                "transport_cost_per_quintal": 10,
                "transport_rate_per_quintal_per_km": 1},
    ).json()
    by_name = {m["market_name"]: m for m in net["markets"]}
    agra, aligarh = by_name["Agra"], by_name["Aligarh"]
    assert agra["estimated_transport_cost_per_quintal"] == 10  # distance 0
    assert agra["estimated_net_price_per_quintal"] == 1190
    assert agra["estimated_net_total"] == 1190 * 20
    assert aligarh["estimated_transport_cost_per_quintal"] > 10
    assert aligarh["estimated_net_price_per_quintal"] == (
        1350 - aligarh["estimated_transport_cost_per_quintal"])
    assert net["markets"][0]["rank"] == 1
    assert net["quantity_quintals"] == 20

    invalid = client.get(
        "/api/v1/markets/compare",
        params={"crop_id": 1, "market_id": 1, "quantity_quintals": 0},
    )
    assert invalid.status_code == 422

    climate = client.get(
        "/api/v1/environment/climate-stress",
        params={"crop_id": 1, "market_id": 1},
    )
    assert climate.status_code == 200
    body = climate.json()
    assert body["score"] is not None and 0 <= body["score"] <= 100
    assert body["band"] in {"low", "moderate", "high", "severe"}
    assert {c["key"] for c in body["components"]} == {
        "rainfall_stress", "heat_stress",
        "temperature_anomaly_stress", "heavy_rain_stress"}
    assert body["explanation_en"] and body["explanation_hi"]
    assert body["confidence"] == "low"  # single seeded weather day


def test_not_found(client: TestClient) -> None:
    response = client.get(
        "/api/v1/prices/history", params={"crop_id": 999, "market_id": 1}
    )
    assert response.status_code == 404


def test_sell_hold_endpoint_and_validation(client: TestClient) -> None:
    response = client.post(
        "/api/v1/decision/sell-hold",
        json={
            "quantity_quintals": 100,
            "current_price_per_quintal": 2000,
            "forecast_price_per_quintal": 2600,
            "forecast_lower_per_quintal": 2450,
            "forecast_upper_per_quintal": 2750,
            "days_to_hold": 14,
            "storage_cost_per_quintal_per_day": 2,
            "transport_cost_now_total": 3000,
            "perishability": "low",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["recommendation"] == "hold_may_be_beneficial"
    assert body["net_gain_expected"] > 0
    assert "not guaranteed" in body["disclaimer"]

    invalid = client.post(
        "/api/v1/decision/sell-hold",
        json={
            "quantity_quintals": -5,
            "current_price_per_quintal": 2000,
            "forecast_price_per_quintal": 2600,
            "days_to_hold": 14,
        },
    )
    assert invalid.status_code == 422

    bad_range = client.post(
        "/api/v1/decision/sell-hold",
        json={
            "quantity_quintals": 10,
            "current_price_per_quintal": 2000,
            "forecast_price_per_quintal": 2600,
            "forecast_lower_per_quintal": 2800,
            "forecast_upper_per_quintal": 2400,
            "days_to_hold": 14,
        },
    )
    assert bad_range.status_code == 422


def test_extreme_numeric_inputs_are_rejected_not_500(client: TestClient) -> None:
    """inf/huge/tiny inputs must 422, never overflow to Infinity or crash."""
    huge = client.post(
        "/api/v1/decision/sell-hold",
        json={"quantity_quintals": 1e308, "current_price_per_quintal": 1e308,
              "forecast_price_per_quintal": 1100, "days_to_hold": 7},
    )
    assert huge.status_code == 422

    infinite = client.post(
        "/api/v1/decision/sell-hold",
        content='{"quantity_quintals": 1e999, "current_price_per_quintal": 1000,'
                ' "forecast_price_per_quintal": 1100, "days_to_hold": 7}',
        headers={"Content-Type": "application/json"},
    )
    assert infinite.status_code == 422

    # Near-zero quantity + extreme spoilage underflowed remaining quantity
    # to 0 and divided by it (500) before input caps were added.
    underflow = client.post(
        "/api/v1/decision/sell-hold",
        json={"quantity_quintals": 0.01, "current_price_per_quintal": 1000,
              "forecast_price_per_quintal": 1100, "days_to_hold": 90,
              "spoilage_percent_per_day": 99.999},
    )
    assert underflow.status_code == 422

    for params in (
        {"crop_id": 1, "market_id": 1, "quantity_quintals": "inf",
         "transport_cost_per_quintal": 10},
        {"crop_id": 1, "market_id": 1, "quantity_quintals": 1e308,
         "transport_cost_per_quintal": 1e308},
        {"crop_id": 1, "market_id": 1, "transport_rate_per_quintal_per_km": -1},
    ):
        response = client.get("/api/v1/markets/compare", params=params)
        assert response.status_code == 422, params


def test_frontend_contract_query_params(client: TestClient) -> None:
    """Query names the React client sends: state_id/crop_id, horizon_days."""
    markets = client.get(
        "/api/v1/markets", params={"state_id": 1, "crop_id": 1}
    ).json()
    assert {m["name"] for m in markets} == {"Agra", "Aligarh"}
    assert all(isinstance(m["id"], int) and m["state_id"] == 1 for m in markets)

    assert client.get(
        "/api/v1/markets", params={"state_id": 999, "crop_id": 1}
    ).json() == []

    metrics = client.get(
        "/api/v1/model/metrics", params={"crop_id": 1, "horizon_days": 7}
    ).json()
    assert metrics[0]["model_version"] == "test-v1"
    assert metrics[0]["mape_percent"] == 3.5
