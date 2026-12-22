"""Climate Stress Index: a transparent, descriptive 0-100 score.

This is NOT a causal model and does not predict prices. It summarises how
unusual/stressful the most recent 30 days of weather were for a market,
relative to the same calendar window in earlier years stored in the DB.

Components (points, before renormalisation for missing data):
- rainfall_stress (35): |recent/normal - 1| capped at 1, x35, when the
  normal 30-day rainfall is >= 20 mm. In normally-dry windows (<20 mm)
  only excess rain counts: min(excess_mm/100, 1) x35, because a small
  absolute deficit in a dry season is not by itself unusual stress.
- heat_stress (25): min(heat_days_above_40c/10, 1) x15 plus
  min(max(avg_max_temp_anomaly_c, 0)/5, 1) x10.
- temperature_anomaly_stress (20): min(|mean_temp_anomaly_c|/5, 1) x20
  (unusually hot OR cold).
- heavy_rain_stress (20): min(heavy_rain_days_ge_64_5mm/3, 1) x20.

Season is used to pick the like-for-like baseline window and is reported
as context; it adds no points by itself (being summer is not "stress").
If a component cannot be computed (e.g. no baseline years), it is marked
unavailable and the total is renormalised over the available maximum, so
missing data never silently counts as zero stress. Confidence reflects
recent-record completeness and the number of baseline years.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable, Optional, Sequence


@dataclass(frozen=True)
class WeatherDay:
    day: date
    temperature_max_c: Optional[float] = None
    temperature_mean_c: Optional[float] = None
    rain_mm: Optional[float] = None


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def season_for(day: date) -> dict:
    """Indian crop/climate season labels for a date (approximate)."""
    month = day.month
    crop = (
        "Kharif" if month in (6, 7, 8, 9, 10)
        else "Rabi" if month in (11, 12, 1, 2)
        else "Zaid"
    )
    climate = (
        "Monsoon" if month in (6, 7, 8, 9)
        else "Summer" if month in (3, 4, 5)
        else "Winter" if month in (12, 1, 2)
        else "Post-monsoon"
    )
    hindi = {
        "Kharif": "खरीफ़", "Rabi": "रबी", "Zaid": "ज़ायद",
        "Monsoon": "मानसून", "Summer": "गर्मी", "Winter": "सर्दी",
        "Post-monsoon": "मानसून के बाद",
    }
    return {
        "crop_season": crop,
        "crop_season_hi": hindi[crop],
        "climate_season": climate,
        "climate_season_hi": hindi[climate],
    }


def _summary(days: Sequence[WeatherDay]) -> dict:
    rain = [d.rain_mm for d in days if d.rain_mm is not None]
    mean_t = [d.temperature_mean_c for d in days if d.temperature_mean_c is not None]
    max_t = [d.temperature_max_c for d in days if d.temperature_max_c is not None]
    return {
        "records": len(days),
        "rainfall_total_mm": round(sum(rain), 1) if rain else None,
        "rainy_days": sum(1 for v in rain if v >= 1.0),
        "heavy_rain_days": sum(1 for v in rain if v >= 64.5),
        "max_daily_rain_mm": round(max(rain), 1) if rain else None,
        "average_temperature_mean_c": (
            round(sum(mean_t) / len(mean_t), 2) if mean_t else None),
        "average_temperature_max_c": (
            round(sum(max_t) / len(max_t), 2) if max_t else None),
        "heat_days_above_40c": sum(1 for v in max_t if v > 40),
    }


def _median(values: Iterable[Optional[float]]) -> Optional[float]:
    vals = [v for v in values if v is not None]
    return round(statistics.median(vals), 2) if vals else None


def baseline_windows(
    all_days: Sequence[WeatherDay], latest: date, window_days: int = 30,
    min_records: int = 20,
) -> list[list[WeatherDay]]:
    """Same calendar window ending on latest's month-day, earlier years."""
    by_date = {d.day: d for d in all_days}
    windows = []
    years = sorted({d.day.year for d in all_days if d.day.year < latest.year})
    for year in years:
        try:
            end = date(year, latest.month, latest.day)
        except ValueError:  # 29 Feb -> 28 Feb in non-leap years
            end = date(year, latest.month, 28)
        start = end - timedelta(days=window_days - 1)
        rows = [by_date[start + timedelta(days=i)] for i in range(window_days)
                if start + timedelta(days=i) in by_date]
        if len(rows) >= min_records:
            windows.append(rows)
    return windows


def climate_stress_index(
    recent: Sequence[WeatherDay],
    baseline: Sequence[Sequence[WeatherDay]],
    latest: date,
    window_days: int = 30,
) -> dict:
    """Compute the index from recent days + baseline-year windows."""
    cur = _summary(recent)
    base_summaries = [_summary(w) for w in baseline]
    normal_rain = _median(s["rainfall_total_mm"] for s in base_summaries)
    normal_mean_t = _median(s["average_temperature_mean_c"] for s in base_summaries)
    normal_max_t = _median(s["average_temperature_max_c"] for s in base_summaries)

    rain_anomaly_pct = None
    if cur["rainfall_total_mm"] is not None and normal_rain:
        rain_anomaly_pct = round(
            (cur["rainfall_total_mm"] - normal_rain) / normal_rain * 100, 1)
    temp_anomaly = None
    if cur["average_temperature_mean_c"] is not None and normal_mean_t is not None:
        temp_anomaly = round(cur["average_temperature_mean_c"] - normal_mean_t, 2)
    max_temp_anomaly = None
    if cur["average_temperature_max_c"] is not None and normal_max_t is not None:
        max_temp_anomaly = round(cur["average_temperature_max_c"] - normal_max_t, 2)

    components = []

    # --- Rainfall stress (35) ---
    if cur["rainfall_total_mm"] is not None and normal_rain is not None:
        if normal_rain >= 20:
            ratio = cur["rainfall_total_mm"] / normal_rain
            score = _clamp01(abs(ratio - 1.0)) * 35
            detail_en = (f"{cur['rainfall_total_mm']} mm in {window_days} days vs "
                         f"a normal of about {normal_rain} mm "
                         f"({rain_anomaly_pct:+.0f}%).")
            detail_hi = (f"{window_days} दिनों में {cur['rainfall_total_mm']} मिमी वर्षा, "
                         f"सामान्य लगभग {normal_rain} मिमी "
                         f"({rain_anomaly_pct:+.0f}%)।")
        else:
            excess = max(0.0, cur["rainfall_total_mm"] - normal_rain)
            score = _clamp01(excess / 100.0) * 35
            detail_en = (f"Normally dry window (normal about {normal_rain} mm); "
                         f"recent rainfall {cur['rainfall_total_mm']} mm, so only "
                         "excess rain adds stress points.")
            detail_hi = (f"सामान्यतः सूखा समय (सामान्य लगभग {normal_rain} मिमी); "
                         f"हाल की वर्षा {cur['rainfall_total_mm']} मिमी, इसलिए केवल "
                         "अतिरिक्त वर्षा पर अंक मिलते हैं।")
        components.append({
            "key": "rainfall_stress", "score": round(score, 1), "max_score": 35,
            "available": True, "value": cur["rainfall_total_mm"],
            "normal": normal_rain, "unit": "mm",
            "detail_en": detail_en, "detail_hi": detail_hi,
        })
    else:
        components.append({
            "key": "rainfall_stress", "score": None, "max_score": 35,
            "available": False, "value": cur["rainfall_total_mm"],
            "normal": normal_rain, "unit": "mm",
            "detail_en": "Not enough baseline years to compare rainfall.",
            "detail_hi": "वर्षा की तुलना के लिए पर्याप्त पिछले वर्ष उपलब्ध नहीं हैं।",
        })

    # --- Heat stress (25) ---
    heat_day_points = _clamp01(cur["heat_days_above_40c"] / 10) * 15
    if max_temp_anomaly is not None:
        heat_score = heat_day_points + _clamp01(max(max_temp_anomaly, 0) / 5) * 10
        heat_detail_en = (f"{cur['heat_days_above_40c']} days above 40°C; average "
                          f"daily maximum is {max_temp_anomaly:+.1f}°C vs normal.")
        heat_detail_hi = (f"40°C से ऊपर के {cur['heat_days_above_40c']} दिन; औसत "
                          f"अधिकतम तापमान सामान्य से {max_temp_anomaly:+.1f}°C है।")
        heat_max = 25
    else:
        heat_score, heat_max = heat_day_points, 15
        heat_detail_en = (f"{cur['heat_days_above_40c']} days above 40°C "
                          "(no baseline for temperature anomaly).")
        heat_detail_hi = (f"40°C से ऊपर के {cur['heat_days_above_40c']} दिन "
                          "(तापमान अंतर के लिए आधार वर्ष नहीं हैं)।")
    components.append({
        "key": "heat_stress", "score": round(heat_score, 1),
        "max_score": heat_max, "available": True,
        "value": cur["heat_days_above_40c"], "normal": None, "unit": "days",
        "detail_en": heat_detail_en, "detail_hi": heat_detail_hi,
    })

    # --- Temperature anomaly stress (20) ---
    if temp_anomaly is not None:
        components.append({
            "key": "temperature_anomaly_stress",
            "score": round(_clamp01(abs(temp_anomaly) / 5) * 20, 1),
            "max_score": 20, "available": True, "value": temp_anomaly,
            "normal": 0, "unit": "°C",
            "detail_en": f"Mean temperature is {temp_anomaly:+.1f}°C vs the same "
                         "period in earlier years.",
            "detail_hi": f"औसत तापमान पिछले वर्षों की इसी अवधि से "
                         f"{temp_anomaly:+.1f}°C है।",
        })
    else:
        components.append({
            "key": "temperature_anomaly_stress", "score": None, "max_score": 20,
            "available": False, "value": None, "normal": None, "unit": "°C",
            "detail_en": "Not enough baseline years to compare temperature.",
            "detail_hi": "तापमान की तुलना के लिए पर्याप्त पिछले वर्ष उपलब्ध नहीं हैं।",
        })

    # --- Heavy-rain stress (20) ---
    components.append({
        "key": "heavy_rain_stress",
        "score": round(_clamp01(cur["heavy_rain_days"] / 3) * 20, 1),
        "max_score": 20, "available": True, "value": cur["heavy_rain_days"],
        "normal": _median(s["heavy_rain_days"] for s in base_summaries),
        "unit": "days",
        "detail_en": f"{cur['heavy_rain_days']} heavy-rain days (≥64.5 mm/day) "
                     f"in the last {window_days} days.",
        "detail_hi": f"पिछले {window_days} दिनों में {cur['heavy_rain_days']} "
                     "भारी वर्षा वाले दिन (≥64.5 मिमी/दिन)।",
    })

    available_max = sum(c["max_score"] for c in components if c["available"])
    raw = sum(c["score"] for c in components if c["available"] and c["score"])
    score = round(raw / available_max * 100, 1) if available_max else None
    band = (
        None if score is None else
        "low" if score < 25 else
        "moderate" if score < 50 else
        "high" if score < 75 else "severe"
    )
    completeness = min(1.0, len(recent) / window_days) if window_days else 0
    confidence = (
        "high" if completeness >= 0.9 and len(baseline) >= 3 else
        "medium" if completeness >= 0.7 and len(baseline) >= 1 else "low"
    )
    season = season_for(latest)
    band_hi = {"low": "कम", "moderate": "मध्यम", "high": "अधिक",
               "severe": "गंभीर"}.get(band, "")
    explanation_en = (
        f"Climate stress is {band} ({score}/100) for the {window_days} days up to "
        f"{latest.isoformat()} ({season['climate_season']}, {season['crop_season']} "
        "season). This describes recent weather only; it does not prove weather "
        "caused any price change, and prices also depend on arrivals, demand, "
        "policy and transport."
    )
    explanation_hi = (
        f"{latest.isoformat()} तक के {window_days} दिनों के लिए जलवायु तनाव "
        f"{band_hi} है ({score}/100) ({season['climate_season_hi']}, "
        f"{season['crop_season_hi']} मौसम)। यह केवल हाल के मौसम का वर्णन है; "
        "इससे यह सिद्ध नहीं होता कि मौसम से भाव बदला, क्योंकि भाव आवक, मांग, "
        "नीति और परिवहन पर भी निर्भर करता है।"
    )
    return {
        "score": score,
        "band": band,
        "window_days": window_days,
        "as_of": latest,
        "season": season,
        "components": components,
        "recent": cur,
        "normal": {
            "rainfall_total_mm": normal_rain,
            "average_temperature_mean_c": normal_mean_t,
            "average_temperature_max_c": normal_max_t,
            "baseline_years": len(baseline),
        },
        "rainfall_anomaly_percent": rain_anomaly_pct,
        "temperature_anomaly_c": temp_anomaly,
        "confidence": confidence,
        "status": "ok" if confidence == "high" else "partial",
        "explanation_en": explanation_en,
        "explanation_hi": explanation_hi,
        "method": (
            "Rainfall deviation vs same-window earlier years (35), heat days + "
            "hot anomaly (25), mean-temperature anomaly (20), heavy-rain days "
            "(20); renormalised when a component is unavailable. Descriptive "
            "index, not a causal price model."
        ),
    }
