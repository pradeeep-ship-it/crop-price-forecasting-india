"""Clean/aggregate selected mandi prices, geocode markets, fetch weather.

Inputs (gitignored, from the Day-1 audit):
  data/processed/mandi_prices_4states_candidate_crops_2021_2026.parquet
  data/processed/selected_markets.csv
Outputs (gitignored under data/processed/):
  daily_prices_selected.parquet   one row per crop-market-day
  market_coordinates.csv          geocoding cache with source/confidence
  weather_daily.parquet           Open-Meteo daily weather per market
  cleaning_audit.json             row/outlier counts for documentation
"""
from __future__ import annotations

import json
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
PRICES_IN = PROCESSED / "mandi_prices_4states_candidate_crops_2021_2026.parquet"
SELECTED_IN = PROCESSED / "selected_markets.csv"
PRICES_OUT = PROCESSED / "daily_prices_selected.parquet"
COORDS_OUT = PROCESSED / "market_coordinates.csv"
WEATHER_OUT = PROCESSED / "weather_daily.parquet"
AUDIT_OUT = PROCESSED / "cleaning_audit.json"

FINAL_CROPS = ["Potato", "Onion", "Wheat", "Mustard", "Paddy"]
WEATHER_START = "2020-01-01"   # 90-day windows + normals before 2021 prices
WEATHER_END = "2026-12-03"     # onion/potato extension end; other crops end 2026-04-20
STATE_CAPITALS = {
    "Uttar Pradesh": ("Lucknow", 26.8467, 80.9462),
    "Bihar": ("Patna", 25.5941, 85.1376),
    "Haryana": ("Chandigarh", 30.7333, 76.7794),
    "Punjab": ("Chandigarh", 30.7333, 76.7794),
}
# Source spellings -> spellings the geocoder understands.
QUERY_ALIASES = {
    "Pilibhit": "Pilibhit", "Pillibhit": "Pilibhit", "Bhatinda": "Bathinda",
    "Hissar": "Hisar", "Raebarelli": "Raebareli", "Raibareilly": "Raebareli",
    "Bulandshahar": "Bulandshahr", "Gulavati": "Gulaothi",
    "Mugrabaadshahpur": "Mungra Badshahpur", "Sheikhpura": "Sheikhpura",
    "Shekhpura": "Sheikhpura", "Aarah": "Arrah", "Tarntaran": "Tarn Taran",
    "Nawanshahr": "Nawanshahr", "Nawanshahar": "Nawanshahr",
    "Mahendragarh-Narnaul": "Narnaul", "Bhagta Bhai Ka": "Bhagta",
    "New Grain Market , Sonipat": "Sonipat",
    "New Grain Market , Sirsa": "Sirsa", "Pukharayan": "Pukhrayan",
}


def load_selected() -> pd.DataFrame:
    sel = pd.read_csv(SELECTED_IN).rename(
        columns={"State": "state", "District": "district"})
    sel = sel[sel["crop"].isin(FINAL_CROPS)].copy()
    assert len(sel) == 51, f"expected 51 combos, got {len(sel)}"
    return sel



KAGGLE_ZIP = ROOT / "data" / "raw" / "kaggle_onion_tomato_potato_2023_2026.zip"
SNAPSHOT_END = pd.Timestamp("2026-04-20")


def load_kaggle_extension(sel: pd.DataFrame) -> pd.DataFrame:
    """Onion/potato rows after the snapshot, for selected markets only.

    Source: Kaggle adrianmcmahon/india-onion-tomato-potato-mandi-prices,
    itself Agmarknet via data.gov.in, GODL-India with attribution
    (see docs/data-freshness-options.md). Flagged odd rows are excluded.
    Matching is on crop+state+canonical market name (unique within the
    selected onion/potato set); district is taken from the selection.
    """
    import io
    import zipfile

    if not KAGGLE_ZIP.exists():
        return pd.DataFrame()
    with zipfile.ZipFile(KAGGLE_ZIP) as zf:
        name = [n for n in zf.namelist() if n.endswith(".parquet")][0]
        raw = pd.read_parquet(io.BytesIO(zf.read(name)))
    raw = raw[(raw["arrival_date"] > SNAPSHOT_END)
              & raw["commodity"].isin(["Onion", "Potato"])
              & raw["flag"].isna()].copy()
    raw["market_canonical"] = (raw["market"].astype(str)
                               .str.replace(r"\s+APMC$", "", regex=True).str.strip())
    raw = raw.rename(columns={"commodity": "crop"})
    wanted = sel[sel["crop"].isin(["Onion", "Potato"])][
        ["crop", "state", "district", "market_canonical"]]
    merged = raw.drop(columns=["district"]).merge(
        wanted, on=["crop", "state", "market_canonical"], how="inner")
    merged["source"] = "kaggle-agmarknet-extension"
    return merged[["crop", "state", "district", "market_canonical",
                   "arrival_date", "variety", "grade", "min_price",
                   "max_price", "modal_price", "source"]]

def clean_and_aggregate(sel: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = pd.read_parquet(PRICES_IN)
    audit: dict = {"input_rows_all_candidates": int(len(df))}
    keys = ["crop", "state", "district", "market_canonical"]
    df = df.merge(sel[keys], on=keys, how="inner")
    df["source"] = "agmarknet-snapshot"
    audit["selected_raw_rows"] = int(len(df))
    ext = load_kaggle_extension(sel)
    audit["kaggle_extension_rows"] = int(len(ext))
    if len(ext):
        audit["kaggle_extension_latest"] = str(ext["arrival_date"].max().date())
        audit["kaggle_extension_by_crop"] = (
            ext.groupby("crop").size().astype(int).to_dict())
        df = pd.concat([df[ext.columns], ext], ignore_index=True)
    audit["selected_combos"] = int(df.groupby(keys).ngroups)

    # Impossible values first.
    bad = df["modal_price"].isna() | (df["modal_price"] <= 0)
    audit["dropped_impossible_modal"] = int(bad.sum())
    df = df[~bad].copy()

    # Crop-level outlier rule: outside [p0.1/3, p99.9*1.5] of the selected
    # rows for that crop is treated as a reporting error (e.g. onion
    # Rs 460,000/q, potato Rs 3/q in the full audit). Genuine spikes inside
    # the wide band are preserved. Bounds are recorded for transparency.
    bounds = {}
    keep = pd.Series(True, index=df.index)
    for crop, grp in df.groupby("crop"):
        lo = grp["modal_price"].quantile(0.001) / 3.0
        hi = grp["modal_price"].quantile(0.999) * 1.5
        bounds[crop] = [round(float(lo), 2), round(float(hi), 2)]
        keep &= ~((df["crop"] == crop) &
                  ((df["modal_price"] < lo) | (df["modal_price"] > hi)))
    audit["outlier_bounds_inr_per_quintal"] = bounds
    audit["dropped_crop_outliers"] = int((~keep).sum())
    audit["dropped_outliers_by_crop"] = (
        df[~keep].groupby("crop").size().astype(int).to_dict())
    df = df[keep].copy()

    # One modal price per crop-market-day: median across variety/grade rows.
    agg = (
        df.groupby(keys + ["arrival_date"], as_index=False)
        .agg(modal_price=("modal_price", "median"),
             min_price=("min_price", "median"),
             max_price=("max_price", "median"),
             source_rows=("modal_price", "size"),
             varieties=("variety", "nunique"),
             source=("source", "first"))
        .rename(columns={"arrival_date": "date", "market_canonical": "market"})
        .sort_values(keys[:-1] + ["market", "date"])
    )
    agg["date"] = pd.to_datetime(agg["date"])
    audit["aggregated_crop_market_days"] = int(len(agg))
    audit["multi_row_days"] = int((agg["source_rows"] > 1).sum())
    audit["date_min"] = str(agg["date"].min().date())
    audit["date_max"] = str(agg["date"].max().date())
    audit["latest_by_crop"] = {
        k: str(v.date()) for k, v in agg.groupby("crop")["date"].max().items()}
    audit["series_latest"] = {
        f"{r.crop}|{r.state}|{r.market}": str(r.date.date())
        for r in agg.groupby(["crop", "state", "market"], as_index=False)["date"].max().itertuples()}
    return agg, audit


def _get_json(url: str, params: dict) -> dict:
    req = urllib.request.Request(
        f"{url}?{urllib.parse.urlencode(params)}",
        headers={"User-Agent": "crop-price-forecasting-india/0.1 (placement project)"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text))
    return "".join(c for c in text if not unicodedata.combining(c)).lower().strip()


def _geocode(query: str, state: str, district: str) -> dict | None:
    try:
        data = _get_json("https://geocoding-api.open-meteo.com/v1/search",
                         {"name": query, "count": 10, "language": "en",
                          "format": "json"})
    except Exception:
        return None
    results = [r for r in data.get("results", [])
               if r.get("country_code") == "IN"]
    if not results:
        return None
    state_matches = [r for r in results if _norm(r.get("admin1", "")) == _norm(state)]
    pool = state_matches or []
    if not pool:
        return None
    # Prefer a result whose district (admin2) matches ours.
    for r in pool:
        if _norm(district) in _norm(r.get("admin2", "")) or \
                _norm(r.get("admin2", "")) in _norm(district):
            return {**r, "_confidence": "high"}
    return {**pool[0], "_confidence": "medium"}


def geocode_markets(sel: pd.DataFrame, refresh: bool = False) -> pd.DataFrame:
    markets = (sel[["state", "district", "market_canonical"]]
               .drop_duplicates().rename(columns={"market_canonical": "market"})
               .sort_values(["state", "district", "market"]).reset_index(drop=True))
    if COORDS_OUT.exists() and not refresh:
        cached = pd.read_csv(COORDS_OUT)
        if len(cached) == len(markets):
            print(f"coordinates: using cache {COORDS_OUT.name} ({len(cached)} markets)")
            return cached
    rows = []
    for m in markets.itertuples():
        market_q = QUERY_ALIASES.get(m.market, m.market)
        district_q = QUERY_ALIASES.get(m.district, m.district)
        hit = _geocode(market_q, m.state, m.district)
        source = "open-meteo-geocoding:market"
        if hit is None:
            hit = _geocode(district_q, m.state, m.district)
            source = "open-meteo-geocoding:district-fallback"
            if hit is not None:
                hit["_confidence"] = "low-district"
        if hit is None:
            capital, lat, lon = STATE_CAPITALS[m.state]
            rows.append(dict(state=m.state, district=m.district, market=m.market,
                             latitude=lat, longitude=lon,
                             matched_name=capital, matched_admin1=m.state,
                             matched_admin2="", source="state-capital-fallback",
                             confidence="fallback-capital", query=market_q))
        else:
            rows.append(dict(state=m.state, district=m.district, market=m.market,
                             latitude=hit["latitude"], longitude=hit["longitude"],
                             matched_name=hit.get("name", ""),
                             matched_admin1=hit.get("admin1", ""),
                             matched_admin2=hit.get("admin2", ""),
                             source=source, confidence=hit["_confidence"],
                             query=market_q))
        time.sleep(0.15)  # be polite to the free API
    coords = pd.DataFrame(rows)
    coords.to_csv(COORDS_OUT, index=False)
    print(coords["confidence"].value_counts().to_dict())
    return coords


def fetch_weather(coords: pd.DataFrame, refresh: bool = False) -> pd.DataFrame:
    if WEATHER_OUT.exists() and not refresh:
        cached = pd.read_parquet(WEATHER_OUT)
        print(f"weather: using cache {WEATHER_OUT.name} ({len(cached)} rows)")
        return cached
    frames = []
    daily_vars = ("temperature_2m_max,temperature_2m_min,temperature_2m_mean,"
                  "precipitation_sum,rain_sum,relative_humidity_2m_mean")
    for c in coords.itertuples():
        payload = _get_json(
            "https://archive-api.open-meteo.com/v1/archive",
            {"latitude": c.latitude, "longitude": c.longitude,
             "start_date": WEATHER_START, "end_date": WEATHER_END,
             "daily": daily_vars, "timezone": "Asia/Kolkata"})
        d = payload["daily"]
        frame = pd.DataFrame({
            "date": pd.to_datetime(d["time"]),
            "temperature_max_c": d["temperature_2m_max"],
            "temperature_min_c": d["temperature_2m_min"],
            "temperature_mean_c": d["temperature_2m_mean"],
            "precipitation_mm": d["precipitation_sum"],
            "rain_mm": d["rain_sum"],
            "relative_humidity_percent": d["relative_humidity_2m_mean"],
        })
        frame["state"], frame["district"], frame["market"] = c.state, c.district, c.market
        frames.append(frame)
        print(f"weather {c.market} ({c.state}): {len(frame)} days")
        time.sleep(0.15)
    weather = pd.concat(frames, ignore_index=True)
    weather.to_parquet(WEATHER_OUT, index=False)
    return weather


def main(refresh: bool = False) -> None:
    sel = load_selected()
    prices, audit = clean_and_aggregate(sel)
    prices.to_parquet(PRICES_OUT, index=False)
    coords = geocode_markets(sel, refresh=refresh)
    weather = fetch_weather(coords, refresh=refresh)
    audit["markets_geocoded"] = int(len(coords))
    audit["geocode_confidence"] = coords["confidence"].value_counts().astype(int).to_dict()
    audit["weather_rows"] = int(len(weather))
    audit["weather_date_min"] = str(weather["date"].min().date())
    audit["weather_date_max"] = str(weather["date"].max().date())
    AUDIT_OUT.write_text(json.dumps(audit, indent=2))
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    import sys
    main(refresh="--refresh" in sys.argv)
