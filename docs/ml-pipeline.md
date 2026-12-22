# ML Pipeline — Crop Price Forecasting

**Built:** 21 December 2026
**Model version:** `xgb-blend-v1`
**Crops:** Potato, Onion, Wheat, Mustard, Paddy
**Coverage:** 51 selected crop-state-market series, 36 markets, UP/Bihar/Haryana/Punjab

## Data and freshness (read this first)

There is **no single live date** for this project. Freshness is per crop and
per series, and the API/UI expose it as `data_as_of` (latest observed price
date for the selected crop-market; forecast `origin_date`).

| Crop | Latest observed price | Source |
|---|---|---|
| Potato | 2026-12-03 (most series; Tulsipur 2026-06-22, Patti 2026-11-23) | Kaggle Agmarknet extension |
| Onion | 2026-12-03 (most series; Tajpur 2026-03-31, Patti 2026-05-26, Gulavati 2026-08-13) | Kaggle Agmarknet extension |
| Wheat | 2026-04-20 | Historical snapshot |
| Mustard | 2026-04-20 | Historical snapshot |
| Paddy | 2026-04-19 (Punjab series end Oct/Nov 2025) | Historical snapshot |

- Historical snapshot: Agmarknet via data.gov.in (GODL-India), filtered
  1,405,740 rows, 2021-01-01..2026-04-20. See `docs/data-audit.md`.
- Onion/potato extension: Kaggle
  `adrianmcmahon/india-onion-tomato-potato-mandi-prices` (Agmarknet via
  data.gov.in, GODL-India with attribution), rows **after 2026-04-20 only**,
  flagged odd rows excluded, matched to selected markets by
  crop+state+canonical market name. 2,788 rows merged (Onion 1,316,
  Potato 1,472). See `docs/data-freshness-options.md`.
- Wheat/mustard/paddy remain at Apr 2026 until Pradeep's free data.gov.in
  API key enables official backfill. Forecasts for those crops are
  forecasts **from their Apr-2026 origin dates**, not live Dec-2026
  forecasts. The India API mirror is a labelled current-price fallback
  only and was **not** used for training.
- Weather: Open-Meteo archive (ERA5 reanalysis), daily, 2020-01-01..
  2026-12-03, for geocoded market coordinates. Geocoding confidence:
  22 high, 10 medium, 4 district-fallback (Tajpur, Khanina, Ellanabad,
  Dera Bassi). Coordinates cache: `data/processed/market_coordinates.csv`
  (gitignored) with source/confidence per market.

## Cleaning and aggregation (`ml/src/prepare_data.py`)

1. Filter to the 51 selected crop-state-market combinations: 52,008 raw
   snapshot rows + 2,788 extension rows.
2. Drop impossible modal prices (≤0/missing): 0 dropped.
3. Crop-level outlier rule: drop rows outside
   `[p0.1/3, p99.9×1.5]` of that crop's selected modal prices.
   Bounds (₹/quintal): Mustard 1416.67–12000, Onion 113.95–10050,
   Paddy 466.67–7794, Potato 41.1–5550, Wheat 523.33–4571.82.
   **14 rows dropped** (Onion 6, Potato 8). Genuine spikes inside the wide
   band are preserved.
4. Aggregate variety/grade rows to **one modal price per crop-market-day**
   (median across varieties/grades; min/max also median). 1,070 of 53,704
   days had multiple source rows.
5. Regularisation happens in feature engineering: daily calendar per
   series, observed/missing indicator, price forward-filled at most
   **7 days** for lag features only. Targets are always observed prices,
   never filled.

Audit counts are written to `data/processed/cleaning_audit.json`.

## Features (`ml/src/features.py`)

One row per forecast origin (an observed-price date): 53,704 origins,
67 model features + crop/state/series one-hots. Leakage rules: features use
only data on/before the origin; weather normals use 2020–2023 only.

- **Price movement (scale-free ratios, not levels):** lag 1/7/14/30/90/364
  vs current, rolling mean 7/14/30/90 vs current, rolling coefficient of
  variation, % change 7/14/30/90d, observed share (30d), days since
  previous observation.
- **Calendar/season:** month/week, day-of-year and month sin/cos,
  Kharif/Rabi/Zaid, monsoon/summer/winter flags, year.
- **Environmental:** rainfall sums, rainy days (≥1 mm), heavy-rain days
  (≥64.5 mm), mean/max temperature, heat days (>40 °C), humidity over
  7/30/90-day windows ending at the origin; lagged 30-day rainfall/
  temperature at 30/90-day lags (growing-season effects); temperature and
  rainfall anomalies vs 2020–2023 day-of-year normals (10-day bins).

## Model (`ml/src/train.py`)

Direct models per horizon (7/14/30 days), one global XGBoost model per
horizon across all crops/series. Target is
`log(price at origin+horizon / price at origin)`; the target price is the
first observed price in `[origin+h, origin+h+3]` (mandis don't report
daily; actual gap recorded). Prediction intervals are the 10th–90th
percentile of pooled backtest residuals by crop+horizon.

**Honest model-selection finding:** unshrunk XGBoost was *worse* than the
naive last-price baseline (7d MAPE 7.04% vs 6.34%). Mandi prices are close
to a random walk at these horizons. The shipped model therefore blends
toward naive: `predicted = current × exp(0.4 × xgboost_log_ratio)`, with
shallower trees (depth 3, 250 trees). Hyperparameters/shrinkage were
selected on the backtest folds below, so pooled metrics are mildly
optimistic — a future untouched holdout should confirm them.

XGBoost note: installed as `xgboost==2.1.4 --no-deps` in the project venv
because the default install pulls a ~200 MB CUDA dependency that failed to
download here; LightGBM is installed as a fallback but was not needed.

## Validation design and results

Chronological backtest, three folds entirely before the Nov-2025
market-naming discontinuity. Training origins must have target dates
before each fold's test window. Pooled results (₹/quintal):

| Horizon | Model | MAE | RMSE | MAPE % | n |
|---:|---|---:|---:|---:|---:|
| 7 | naive | 124.32 | 238.71 | 6.34 | 8,753 |
| 7 | seasonal naive | 691.51 | 926.83 | 32.70 | 8,753 |
| 7 | **xgboost_blend** | 125.57 | **228.59** | 6.36 | 8,753 |
| 14 | naive | 170.63 | 301.56 | 8.50 | 8,650 |
| 14 | seasonal naive | 695.19 | 939.79 | 32.02 | 8,650 |
| 14 | **xgboost_blend** | 173.12 | **291.68** | 8.54 | 8,650 |
| 30 | naive | 256.53 | 403.78 | 12.74 | 8,538 |
| 30 | seasonal naive | 716.91 | 972.19 | 32.13 | 8,538 |
| 30 | **xgboost_blend** | **255.66** | **386.23** | **12.56** | 8,538 |

Per-crop 30-day MAPE (blend vs naive): Mustard 3.65 vs 3.79, Onion 17.73
vs 18.16, Potato 15.69 vs 15.99, Wheat 3.98 vs 3.77, Paddy 3.47 vs 2.79.
Staples (wheat/paddy/mustard, MSP-influenced) are far more predictable than
onion/potato. Full tables: `ml/models/backtest_metrics.csv`,
`ml/models/backtest_fold_metrics.csv`, `ml/models/metrics.json`.
Top features include Rabi season, recent rolling-mean ratios, 30/90-day
temperature, heat days, and seasonality — environmental features carry
real weight, especially at 30 days (`ml/models/feature_importance.csv`).

## Forecasts and database

Final models train on all origins with observed targets (51,715 / 51,025 /
49,304 origins for 7/14/30d) and forecast from each series' latest
observed date: **153 forecasts** (51 series × 3 horizons). Origin dates
range 2025-10-24 (Punjab paddy) to 2026-12-03 (onion/potato); target dates
2025-10-31..2027-01-02. Artefacts: `ml/models/xgboost_h{7,14,30}.joblib`
(gitignored); metrics/importance CSV+JSON kept in git.

`ml/src/ingest.py` populates `backend/crop_forecast.db` (SQLite, gitignored)
using the backend SQLAlchemy models. Verified counts: states 4, districts
28, markets 36, crops 5, daily_prices 53,704, daily_weather 91,044,
forecasts 153, model_metrics 54. API history/forecast responses include
`latest_price_date`/`data_as_of`/`origin_date`/`freshness_note`;
environment windows end at the crop-market's latest price date so
Apr-2026 crops don't show Dec-2026 weather.

## How to rerun (Windows)

```powershell
cd crop-price-forecasting-india
py -m venv .venv
.venv\Scripts\activate
pip install -r ml\requirements.txt
pip install -r backend\requirements.txt
python ml\src\run_pipeline.py          # prepare -> train -> ingest
python ml\src\run_pipeline.py --refresh  # re-geocode + re-fetch weather
cd backend
uvicorn app.main:app --reload
```

Prerequisites: the gitignored inputs from the audit
(`data/processed/mandi_prices_4states_candidate_crops_2021_2026.parquet`,
`data/processed/selected_markets.csv`) and, for the onion/potato extension,
`data/raw/kaggle_onion_tomato_potato_2023_2026.zip`. Without the zip the
pipeline still runs; onion/potato simply end at 2026-04-20.

## Limitations

1. **Freshness blocker:** wheat/mustard/paddy end Apr 2026 (Punjab paddy
   Oct/Nov 2025). Official data.gov.in backfill needs Pradeep's free API
   key in local `.env`. Do not claim live prices for those crops.
2. Blend only matches naive MAPE at 7/14 days (better RMSE; better MAPE
   at 30d). Directional signal exists but is modest; intervals matter.
3. Hyperparameters were selected on the reported backtest folds.
4. No arrivals, MSP, fuel, or demand features in the source data.
5. Weather is ERA5 reanalysis at geocoded market/district coordinates,
   not mandi-level station observations; 4 markets use district fallback.
6. Seasonal wheat/paddy series in Haryana/Punjab have long reporting gaps;
   their forecasts rely more on pooled cross-series patterns.
7. Market renaming after Nov 2025 is handled only via canonical names;
   renamed-beyond-suffix markets would need manual mapping.
