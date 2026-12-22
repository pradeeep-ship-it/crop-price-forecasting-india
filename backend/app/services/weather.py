"""Open-Meteo weather client.

The MVP uses Open-Meteo for historical and forecast daily weather because it
is free for non-commercial use and does not require an API key. This module
uses only the Python standard library so the weather contract can be tested
before the full backend environment is installed.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date
from typing import Any

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
DAILY_VARIABLES = (
    "temperature_2m_max",
    "temperature_2m_min",
    "temperature_2m_mean",
    "precipitation_sum",
    "rain_sum",
)


@dataclass(frozen=True)
class DailyWeather:
    date: date
    temperature_max_c: float | None
    temperature_min_c: float | None
    temperature_mean_c: float | None
    precipitation_mm: float | None
    rain_mm: float | None


def _get_json(url: str, params: dict[str, Any], timeout: int = 20) -> dict[str, Any]:
    query = urllib.parse.urlencode(params)
    request = urllib.request.Request(
        f"{url}?{query}",
        headers={"User-Agent": "crop-price-forecasting-india/0.1"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def parse_daily_weather(payload: dict[str, Any]) -> list[DailyWeather]:
    """Convert Open-Meteo parallel daily arrays into typed records."""
    daily = payload.get("daily") or {}
    dates = daily.get("time") or []

    def value(name: str, index: int) -> float | None:
        values = daily.get(name) or []
        if index >= len(values) or values[index] is None:
            return None
        return float(values[index])

    return [
        DailyWeather(
            date=date.fromisoformat(day),
            temperature_max_c=value("temperature_2m_max", index),
            temperature_min_c=value("temperature_2m_min", index),
            temperature_mean_c=value("temperature_2m_mean", index),
            precipitation_mm=value("precipitation_sum", index),
            rain_mm=value("rain_sum", index),
        )
        for index, day in enumerate(dates)
    ]


def fetch_historical_weather(
    latitude: float,
    longitude: float,
    start_date: date,
    end_date: date,
) -> list[DailyWeather]:
    payload = _get_json(
        ARCHIVE_URL,
        {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "daily": ",".join(DAILY_VARIABLES),
            "timezone": "Asia/Kolkata",
        },
    )
    return parse_daily_weather(payload)


def fetch_forecast_weather(
    latitude: float,
    longitude: float,
    forecast_days: int = 14,
) -> list[DailyWeather]:
    if forecast_days not in {7, 14}:
        raise ValueError("forecast_days must be 7 or 14 for the MVP weather forecast")
    payload = _get_json(
        FORECAST_URL,
        {
            "latitude": latitude,
            "longitude": longitude,
            "forecast_days": forecast_days,
            "daily": ",".join(DAILY_VARIABLES),
            "timezone": "Asia/Kolkata",
        },
    )
    return parse_daily_weather(payload)
