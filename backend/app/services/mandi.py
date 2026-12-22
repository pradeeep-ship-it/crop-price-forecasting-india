"""Net Mandi Score: transparent multi-factor market comparison.

Transport is never invented: estimated net price is only computed from
transport inputs the user supplies (flat ₹/quintal and/or
₹/quintal/km x straight-line distance). Without them, net fields are
None and ranking falls back to the score, whose price component then
uses the headline modal price and is labelled as such.

Score components (renormalised over available maximum):
- price (50): 50 x effective_price / best effective price in the list
  (effective = estimated net price when available, else headline modal).
- distance (15): 15 x (1 - min(distance_km, 200)/200).
- freshness (15): 15 x (1 - min(age_days_vs_newest, 30)/30).
- trend (10): 30-day price change mapped -10% -> 0, 0% -> 5, +10% -> 10.
- stability (10): coefficient of variation of observed modal prices in
  the last 90 days mapped CV 0 -> 10, CV >= 0.25 -> 0.
"""

from __future__ import annotations

import statistics
from datetime import date
from typing import Optional, Sequence


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def trend_and_volatility(
    history: Sequence[tuple[date, float]], latest_date: date, latest_price: float,
) -> tuple[Optional[float], Optional[float], int]:
    """Return (trend_percent_30d, coefficient_of_variation_90d, obs_90d)."""
    rows = sorted(history)
    # Price closest to 30 days before latest, within 15-45 days before.
    candidates = [(abs((latest_date - d).days - 30), price)
                  for d, price in rows
                  if 15 <= (latest_date - d).days <= 45 and price > 0]
    trend = None
    if candidates and latest_price > 0:
        _, past = min(candidates)
        trend = round((latest_price - past) / past * 100, 2)
    recent = [price for d, price in rows
              if 0 <= (latest_date - d).days <= 90 and price > 0]
    cv = None
    if len(recent) >= 5:
        mean = statistics.fmean(recent)
        if mean > 0:
            cv = round(statistics.pstdev(recent) / mean, 4)
    return trend, cv, len(recent)


def score_markets(rows: list[dict]) -> list[dict]:
    """Add score/components/rank to comparison rows (mutates copies).

    Each row needs: latest_modal_price, latest_price_date,
    distance_km_from_reference, estimated_net_price_per_quintal (or None),
    trend_percent_30d (or None), volatility_cv_90d (or None).
    Sorting: by estimated net price when any row has one (rows without a
    net estimate go last), otherwise by score. Rank is 1-based in that
    order.
    """
    if not rows:
        return rows
    newest = max(r["latest_price_date"] for r in rows)
    effective = [
        r["estimated_net_price_per_quintal"]
        if r.get("estimated_net_price_per_quintal") is not None
        else r["latest_modal_price"]
        for r in rows
    ]
    best_effective = max(effective) if effective else 0

    for row, eff in zip(rows, effective):
        components = []
        price_basis = ("net" if row.get("estimated_net_price_per_quintal") is not None
                       else "headline")
        components.append({
            "key": "price",
            "score": round(50 * eff / best_effective, 1) if best_effective > 0 else 0.0,
            "max_score": 50, "available": True, "value": round(eff, 2),
            "basis": price_basis,
        })
        distance = row.get("distance_km_from_reference")
        components.append({
            "key": "distance",
            "score": (round(15 * (1 - min(distance, 200) / 200), 1)
                      if distance is not None else None),
            "max_score": 15, "available": distance is not None,
            "value": distance, "basis": "straight_line_km",
        })
        age = (newest - row["latest_price_date"]).days
        components.append({
            "key": "freshness",
            "score": round(15 * (1 - min(max(age, 0), 30) / 30), 1),
            "max_score": 15, "available": True, "value": age,
            "basis": "days_older_than_newest",
        })
        trend = row.get("trend_percent_30d")
        components.append({
            "key": "trend",
            "score": (round(_clamp01((trend + 10) / 20) * 10, 1)
                      if trend is not None else None),
            "max_score": 10, "available": trend is not None,
            "value": trend, "basis": "percent_change_30d",
        })
        cv = row.get("volatility_cv_90d")
        components.append({
            "key": "stability",
            "score": (round((1 - _clamp01(cv / 0.25)) * 10, 1)
                      if cv is not None else None),
            "max_score": 10, "available": cv is not None,
            "value": cv, "basis": "coefficient_of_variation_90d",
        })
        available_max = sum(c["max_score"] for c in components if c["available"])
        raw = sum(c["score"] for c in components
                  if c["available"] and c["score"] is not None)
        row["score_components"] = components
        row["net_mandi_score"] = (
            round(raw / available_max * 100, 1) if available_max else None)
        row["price_basis"] = price_basis

    if any(r.get("estimated_net_price_per_quintal") is not None for r in rows):
        rows.sort(key=lambda r: (
            r.get("estimated_net_price_per_quintal") is None,
            -(r.get("estimated_net_price_per_quintal") or 0),
            -(r.get("net_mandi_score") or 0),
        ))
    else:
        rows.sort(key=lambda r: -(r.get("net_mandi_score") or 0))
    for index, row in enumerate(rows, start=1):
        row["rank"] = index
    return rows
