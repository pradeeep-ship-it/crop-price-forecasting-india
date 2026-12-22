"""Day-1 Agmarknet data audit for the crop price forecasting MVP.

Reads yearly parquet files downloaded into data/raw/, filters to
Uttar Pradesh, Bihar, Haryana and Punjab plus the candidate crops,
writes a filtered processed parquet and summary CSVs under
data/processed/ (both gitignored), and generates docs/data-audit.md.

Run from the project root with the local venv:
    .venv/bin/python ml/src/data_audit.py
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd
import pyarrow.dataset as ds
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
DOCS = ROOT / "docs"
YEARS = list(range(2021, 2027))
STATES = ["Uttar Pradesh", "Bihar", "Haryana", "Punjab"]

# Exact source Commodity -> canonical crop. Deliberately excluded:
# Wheat Atta (processed), Rice (milled), Paddy Basmati (premium segment),
# Sweet Potato, Onion Green, Mustard Oil (processed), Indian Colza (Sarson).
COMMODITY_TO_CROP = {
    "Wheat": "Wheat",
    "Paddy (Dhan)(Common)": "Paddy",
    "Paddy (Common)": "Paddy",
    "Potato": "Potato",
    "Onion": "Onion",
    "Maize": "Maize",
    "Mustard": "Mustard",
}
FINAL_CROPS = ["Potato", "Onion", "Wheat", "Mustard", "Paddy"]
PRE_END = pd.Timestamp("2025-11-05")  # last consistent pre-APMC-suffix date
POST_START = pd.Timestamp("2025-12-01")

# Same-district duplicate-like series in Sheikhpura, Bihar: keep one per crop.
SELECTION_EXCLUSIONS = {
    ("Wheat", "Bihar", "Shekhpura"),
    ("Paddy", "Bihar", "Barbigha"),
}


def md_table(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = [
        "| " + " | ".join(str(c) for c in cols) + " |",
        "| " + " | ".join("---" for _ in cols) + " |",
    ]
    for row in df.itertuples(index=False):
        vals = []
        for v in row:
            if pd.isna(v):
                vals.append("—")
            elif isinstance(v, float):
                vals.append(f"{v:,.2f}".rstrip("0").rstrip("."))
            elif isinstance(v, int):
                vals.append(f"{v:,}")
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def main() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    files = [RAW / f"mandi_daily_{y}.parquet" for y in YEARS]
    missing = [str(f) for f in files if not f.exists()]
    if missing:
        raise SystemExit(f"Missing raw files: {missing}")

    # --- raw file inventory -------------------------------------------------
    inventory = []
    for year, path in zip(YEARS, files):
        pf = pq.ParquetFile(path)
        dates = pd.to_datetime(
            ds.dataset(str(path), format="parquet")
            .to_table(columns=["Arrival_Date"])
            .column(0)
            .to_pandas()
        )
        inventory.append(
            {
                "file": path.name,
                "size_mb": round(path.stat().st_size / 1e6, 1),
                "rows": pf.metadata.num_rows,
                "date_min": dates.min().date().isoformat(),
                "date_max": dates.max().date().isoformat(),
                "distinct_dates": int(dates.nunique()),
                "sha256_first16": hashlib.sha256(path.read_bytes()).hexdigest()[:16],
            }
        )
    inventory_df = pd.DataFrame(inventory)
    schema = pq.ParquetFile(files[0]).schema_arrow

    # --- filter -------------------------------------------------------------
    dataset = ds.dataset([str(f) for f in files], format="parquet")
    table = dataset.to_table(
        filter=ds.field("State").isin(STATES)
        & ds.field("Commodity").isin(list(COMMODITY_TO_CROP))
    )
    df = table.to_pandas()
    df["crop"] = df["Commodity"].map(COMMODITY_TO_CROP)
    df["Arrival_Date"] = pd.to_datetime(df["Arrival_Date"])
    df["market_canonical"] = (
        df["Market"].str.replace(r"\s+APMC$", "", regex=True).str.strip()
    )
    df = df.sort_values(["crop", "State", "District", "market_canonical", "Arrival_Date"])

    processed = df.rename(
        columns={
            "State": "state",
            "District": "district",
            "Market": "market",
            "Commodity": "commodity",
            "Variety": "variety",
            "Grade": "grade",
            "Arrival_Date": "arrival_date",
            "Min_Price": "min_price",
            "Max_Price": "max_price",
            "Modal_Price": "modal_price",
            "Commodity_Code": "commodity_code",
        }
    )[
        [
            "arrival_date", "state", "district", "market", "market_canonical",
            "crop", "commodity", "variety", "grade",
            "min_price", "max_price", "modal_price", "commodity_code",
        ]
    ]
    processed_path = PROCESSED / "mandi_prices_4states_candidate_crops_2021_2026.parquet"
    processed.to_parquet(processed_path, index=False, compression="snappy")

    # --- summaries ----------------------------------------------------------
    def agg(group_cols):
        out = (
            df.groupby(group_cols)
            .agg(
                rows=("Modal_Price", "size"),
                reporting_days=("Arrival_Date", "nunique"),
                markets=("market_canonical", "nunique"),
                districts=("District", "nunique"),
                date_min=("Arrival_Date", "min"),
                latest=("Arrival_Date", "max"),
                median_modal=("Modal_Price", "median"),
            )
            .reset_index()
        )
        out["date_min"] = out["date_min"].dt.date
        out["latest"] = out["latest"].dt.date
        return out

    crop_summary = agg(["crop"]).sort_values("rows", ascending=False)
    crop_state = agg(["crop", "State"]).sort_values(["crop", "State"])
    crop_state.to_csv(PROCESSED / "crop_state_summary.csv", index=False)

    quality_rows = []
    for crop, g in df.groupby("crop"):
        quality_rows.append(
            {
                "crop": crop,
                "rows": len(g),
                "modal_missing": int(g["Modal_Price"].isna().sum()),
                "modal_le_zero": int((g["Modal_Price"] <= 0).sum()),
                "modal_outside_min_max_pct": round(
                    ((g["Modal_Price"] < g["Min_Price"]) | (g["Modal_Price"] > g["Max_Price"])).mean() * 100, 3
                ),
                "exact_duplicates": int(g.duplicated().sum()),
                "median_modal": g["Modal_Price"].median(),
                "p01_modal": g["Modal_Price"].quantile(0.01),
                "p99_modal": g["Modal_Price"].quantile(0.99),
                "min_modal": g["Modal_Price"].min(),
                "max_modal": g["Modal_Price"].max(),
            }
        )
    quality = pd.DataFrame(quality_rows).sort_values("rows", ascending=False)

    market_day = df.groupby(
        ["State", "District", "market_canonical", "crop", "Arrival_Date"]
    ).size()
    multi_pct = (market_day > 1).mean() * 100

    # --- market consistency + selection ------------------------------------
    keys = ["crop", "State", "District", "market_canonical"]
    pre = df[(df["Arrival_Date"] >= "2023-01-01") & (df["Arrival_Date"] <= PRE_END)]
    post = df[df["Arrival_Date"] >= POST_START]
    market_stats = (
        pre.groupby(keys)
        .agg(
            days_2023_to_2025_11_05=("Arrival_Date", "nunique"),
            rows_pre=("Modal_Price", "size"),
            median_modal_pre=("Modal_Price", "median"),
        )
        .reset_index()
        .merge(
            post.groupby(keys)
            .agg(days_post_2025_12=("Arrival_Date", "nunique"))
            .reset_index(),
            on=keys,
            how="left",
        )
        .merge(
            df.groupby(keys)["Arrival_Date"].max().rename("latest").reset_index(),
            on=keys,
            how="left",
        )
    )
    market_stats["days_post_2025_12"] = market_stats["days_post_2025_12"].fillna(0).astype(int)
    market_stats.to_csv(PROCESSED / "market_consistency.csv", index=False)

    selected = []
    for crop in FINAL_CROPS:
        for state in STATES:
            g = market_stats[(market_stats["crop"] == crop) & (market_stats["State"] == state)].copy()
            g = g[g["days_2023_to_2025_11_05"] >= 50]
            if len(g):
                keep = [
                    (c, s, m) not in SELECTION_EXCLUSIONS
                    for c, s, m in zip(g["crop"], g["State"], g["market_canonical"])
                ]
                g = g[keep]
            # Prefer markets still reporting after the Nov/Dec 2025 naming
            # transition; allow a seasonal exception when none do (Punjab paddy).
            strong_post = g[g["days_post_2025_12"] >= 5]
            with_post = g[g["days_post_2025_12"] > 0]
            if len(strong_post) >= 3:
                pool = strong_post
            elif len(with_post):
                pool = with_post
            else:
                pool = g
            top = pool.sort_values(
                ["days_2023_to_2025_11_05", "days_post_2025_12"], ascending=False
            ).head(3)
            selected.append(top)
    selected_df = pd.concat(selected, ignore_index=True)
    selected_df["latest"] = pd.to_datetime(selected_df["latest"]).dt.date
    selected_df.to_csv(PROCESSED / "selected_markets.csv", index=False)

    # transition discontinuity
    monthly = (
        df[df["Arrival_Date"] >= "2025-10-01"]
        .groupby(df["Arrival_Date"].dt.to_period("M").astype(str))
        .agg(rows=("Modal_Price", "size"), markets=("Market", "nunique"),
             apmc_suffix_rows=("Market", lambda s: int(s.str.contains("APMC", case=False).sum())))
        .reset_index()
        .rename(columns={"Arrival_Date": "month"})
    )

    year_crop = (
        df.groupby([df["Arrival_Date"].dt.year.rename("year"), "crop"])
        .size().unstack(fill_value=0).reset_index()
    )

    # --- write audit doc ----------------------------------------------------
    doc = f"""# Day-1 Data Audit — Agmarknet Mandi Prices

**Audit date:** 21 December 2026
**Scope:** Uttar Pradesh, Bihar, Haryana, Punjab; candidate crops wheat, paddy, potato, onion, maize, mustard
**Filtered rows:** {len(df):,}
**Filtered date range:** {df['Arrival_Date'].min().date()} to {df['Arrival_Date'].max().date()}
**Latest filtered record:** {df['Arrival_Date'].max().date()}

## Source and licence

- Historical files were taken from the Hugging Face dataset `vignan188/mandi-india-daily-prices-2001-2026`, yearly parquet files at `data/mandi_daily_by_year/mandi_daily_YYYY.parquet`.
- The dataset is sourced from Agmarknet / data.gov.in (Directorate of Marketing and Inspection, Government of India) and is used under the Government Open Data License – India (GODL-India). Attribution: **Agmarknet, Directorate of Marketing and Inspection, Ministry of Agriculture and Farmers Welfare, Government of India, via data.gov.in.**
- Only 2021–2026 files were downloaded, into `data/raw/` (gitignored; raw data is not committed). A free data.gov.in API key is still recommended for live official updates after this historical snapshot.
- **Freshness warning:** the newest record in this snapshot is {df['Arrival_Date'].max().date()}, so it is a historical training snapshot, not a live feed as of December 2026.

## Raw files downloaded

{md_table(inventory_df)}

## Schema

```text
{schema}
```

Prices are modal/min/max prices as reported by mandis (Agmarknet reports these in ₹/quintal). There is no arrivals quantity, weather, or market coordinates column in these files; weather must be joined separately (Open-Meteo) by district/market location and date.

## Commodity mapping

| Canonical crop | Source Commodity values included |
|---|---|
| Wheat | `Wheat` |
| Paddy | `Paddy (Dhan)(Common)`, `Paddy (Common)` |
| Potato | `Potato` |
| Onion | `Onion` |
| Maize | `Maize` |
| Mustard | `Mustard` |

Deliberately excluded: `Wheat Atta` and `Mustard Oil` (processed products), `Rice` (milled), `Paddy (Dhan)(Basmati)` / `Paddy (Basmati)` (premium segment with different price behaviour), `Sweet Potato`, `Onion Green`, and `Indian Colza (Sarson)` (small and ambiguous for this MVP). All varieties and grades of the included commodities are retained in the processed file; modelling should aggregate to one modal price per crop-market-day (median across varieties/grades) or model the dominant variety, and document the choice.

State names matched exactly: `Uttar Pradesh`, `Bihar`, `Haryana`, `Punjab` (Uttarakhand is a separate state value and was excluded).

## Rows by year and crop (filtered)

{md_table(year_crop)}

## Coverage by crop

{md_table(crop_summary)}

## Coverage by crop and state

{md_table(crop_state)}

Reading this table: Uttar Pradesh dominates every crop. Bihar is usable mainly for potato and onion; Bihar maize and mustard stop in April/May 2023, and Bihar paddy is very sparse. Punjab mustard and maize are sparse, and wheat/paddy in Haryana and Punjab are strongly seasonal (many markets, few reporting days each). The product must show “insufficient data” for weak crop-state combinations instead of fabricating a forecast.

## Modal-price quality

{md_table(quality)}

- No missing, zero, or negative modal prices, and no modal price outside its min–max range, in the filtered data. There are no exact duplicate rows.
- Extreme values still exist (for example onion max ₹460,000/quintal and potato min ₹3/quintal), so outlier handling is mandatory before training: crop-market rolling-median/MAD checks and winsorising or filtering with a documented rule. Do not delete genuine price spikes blindly.
- {len(market_day):,} crop-market-days are present; {(market_day > 1).sum():,} ({multi_pct:.2f}%) have more than one row because of multiple varieties/grades, so aggregation to crop-market-day is required.

## November 2025 naming/coverage discontinuity

Market names gain an `APMC` suffix from December 2025 and reporting volume drops sharply after 5 November 2025. The processed file therefore adds `market_canonical` (trailing ` APMC` removed) so pre/post series can be joined, but renamed markets that changed more than the suffix will still need manual mapping.

{md_table(monthly)}

## Recommended final crops

**Potato, Onion, Wheat, Mustard, and Paddy.** Potato and onion have the strongest four-state coverage; wheat is the key regional staple; mustard and paddy add oilseed/staple diversity with strong Uttar Pradesh and Haryana/Punjab seasonal data. **Maize is dropped from the MVP** because coverage outside Uttar Pradesh is weak and Bihar maize ends in April 2023; it can return as a stretch crop.

## Selected MVP markets

Selection rule: for each final crop-state, rank canonical markets by reporting days from 2023-01-01 to 2025-11-05, require at least 50 such days, prefer markets with at least five reporting days from December 2025 onward when at least three qualify (otherwise any post-transition reporting, with a seasonal exception where none do, e.g. Punjab paddy), and take up to three. One duplicate-like Sheikhpura (Bihar) series per crop was excluded. Crop-state combinations with no qualifying market must be shown as unavailable in the MVP.

{md_table(selected_df[['crop','State','District','market_canonical','days_2023_to_2025_11_05','days_post_2025_12','latest','median_modal_pre']])}

## Outputs

- `data/processed/mandi_prices_4states_candidate_crops_2021_2026.parquet` — filtered rows with snake_case columns plus `crop` and `market_canonical` (gitignored).
- `data/processed/crop_state_summary.csv`, `data/processed/market_consistency.csv`, `data/processed/selected_markets.csv` — audit summaries (gitignored).
- Reproduce with `.venv/bin/python ml/src/data_audit.py` after downloading the raw yearly files into `data/raw/`.

## Limitations and next steps

1. Snapshot ends {df['Arrival_Date'].max().date()}; connect the official data.gov.in/Agmarknet API for current prices before claiming live forecasts.
2. No arrivals, weather, MSP, or coordinates in this dataset; join Open-Meteo weather by geocoded district/market and add MSP/seasonal benchmarks separately.
3. Bihar coverage is thin outside potato/onion; do not promise equal quality across all four states.
4. Market renaming after November 2025 needs a maintained canonical-market mapping table.
5. Outliers and variety/grade multiplicity must be handled in the modelling pipeline with leakage-safe, chronological validation.
"""
    (DOCS / "data-audit.md").write_text(doc, encoding="utf-8")

    print(f"filtered_rows={len(df)}")
    print(f"date_range={df['Arrival_Date'].min().date()}..{df['Arrival_Date'].max().date()}")
    print(f"processed={processed_path} size_mb={processed_path.stat().st_size/1e6:.1f}")
    print(crop_summary.to_string(index=False))
    print(f"selected_market_rows={len(selected_df)}")
    print(selected_df.groupby(['crop', 'State']).size().to_string())


if __name__ == "__main__":
    main()
