"""Climate Stress Index + Net Mandi Score tests (pure services + API)."""

from __future__ import annotations

from datetime import date, timedelta

from app.services.climate import WeatherDay, baseline_windows, climate_stress_index
from app.services.mandi import score_markets, trend_and_volatility


def _window(end: date, rain_per_day: float, tmax: float, tmean: float,
            days: int = 30) -> list[WeatherDay]:
    return [
        WeatherDay(day=end - timedelta(days=days - 1 - i),
                   temperature_max_c=tmax, temperature_mean_c=tmean,
                   rain_mm=rain_per_day)
        for i in range(days)
    ]


def test_climate_stress_normal_weather_scores_low():
    latest = date(2026, 8, 15)
    recent = _window(latest, rain_per_day=5, tmax=33, tmean=28)  # 150 mm
    baseline = [_window(date(y, 8, 15), 5, 33, 28) for y in (2023, 2024, 2025)]
    result = climate_stress_index(recent, baseline, latest)
    assert result["score"] == 0
    assert result["band"] == "low"
    assert result["confidence"] == "high"
    assert result["season"]["climate_season"] == "Monsoon"
    assert "does not prove" in result["explanation_en"]
    assert "सिद्ध नहीं" in result["explanation_hi"]


def test_climate_stress_drought_heat_scores_high():
    latest = date(2026, 5, 15)
    recent = _window(latest, rain_per_day=0, tmax=43, tmean=34)  # dry + heatwave
    baseline = [_window(date(y, 5, 15), 3, 38, 30) for y in (2023, 2024, 2025)]
    result = climate_stress_index(recent, baseline, latest)
    # rainfall 35 (0 vs 90mm) + heat 15+10 (30 heat days, +5C max anomaly)
    # + temp anomaly 16 (4/5*20) + heavy rain 0 = 76
    assert result["score"] == 76.0
    assert result["band"] == "severe"
    by_key = {c["key"]: c for c in result["components"]}
    assert by_key["rainfall_stress"]["score"] == 35
    assert by_key["heat_stress"]["score"] == 25
    assert result["rainfall_anomaly_percent"] == -100.0


def test_climate_stress_missing_baseline_renormalises_not_zero():
    latest = date(2026, 12, 20)
    recent = [WeatherDay(day=latest, temperature_max_c=45,
                         temperature_mean_c=30, rain_mm=80)]
    result = climate_stress_index(recent, [], latest)
    by_key = {c["key"]: c for c in result["components"]}
    assert by_key["rainfall_stress"]["available"] is False
    assert by_key["temperature_anomaly_stress"]["available"] is False
    # Available: heat (1 heat day -> 1.5/15) + heavy rain (1 day -> 6.7/20)
    # renormalised over 35, not silently over 100.
    assert result["score"] == round((1.5 + 6.7) / 35 * 100, 1)  # displayed components
    assert result["confidence"] == "low"
    assert result["status"] == "partial"


def test_baseline_windows_same_calendar_window_prior_years():
    days = []
    for year in (2024, 2025, 2026):
        days += _window(date(year, 4, 20), 1, 35, 28)
    windows = baseline_windows(days, date(2026, 4, 20))
    assert len(windows) == 2
    assert all(len(w) == 30 for w in windows)


def test_trend_and_volatility():
    latest = date(2026, 12, 20)
    history = [(latest - timedelta(days=i), 1000 + i * 0) for i in range(0, 91, 5)]
    history.append((latest - timedelta(days=30), 1000))
    trend, cv, obs = trend_and_volatility(history, latest, 1100)
    assert trend == 10.0
    assert cv is not None and obs >= 5
    trend2, cv2, _ = trend_and_volatility([(latest, 1000)], latest, 1000)
    assert trend2 is None and cv2 is None


def _row(name, price, net, distance, latest=date(2026, 12, 20),
         trend=0.0, cv=0.05):
    return {
        "market_name": name, "latest_modal_price": price,
        "latest_price_date": latest, "distance_km_from_reference": distance,
        "estimated_net_price_per_quintal": net,
        "trend_percent_30d": trend, "volatility_cv_90d": cv,
    }


def test_net_mandi_score_ranks_by_net_price_when_transport_supplied():
    rows = score_markets([
        _row("Far high headline", 1400, 1250, 150),
        _row("Near", 1300, 1290, 10),
    ])
    assert rows[0]["market_name"] == "Near"
    assert rows[0]["rank"] == 1
    assert rows[0]["price_basis"] == "net"
    assert 0 <= rows[0]["net_mandi_score"] <= 100
    keys = {c["key"] for c in rows[0]["score_components"]}
    assert keys == {"price", "distance", "freshness", "trend", "stability"}


def test_net_mandi_score_without_transport_uses_headline_and_labels_it():
    rows = score_markets([
        _row("Cheap stale", 1000, None, 5, latest=date(2026, 11, 1),
             trend=-10, cv=0.25),
        _row("Pricier fresh", 1200, None, 60),
    ])
    assert rows[0]["market_name"] == "Pricier fresh"
    assert all(r["price_basis"] == "headline" for r in rows)
    stale = next(r for r in rows if r["market_name"] == "Cheap stale")
    fresh = {c["key"]: c for c in stale["score_components"]}["freshness"]
    assert fresh["score"] == 0  # >=30 days older than newest
