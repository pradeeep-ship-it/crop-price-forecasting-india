# Fasal Bhav — Crop Price Forecasting for Indian Farmers

ML-based mandi price forecasting and sell/hold decision support for farmers
and traders in **Uttar Pradesh, Bihar, Haryana, and Punjab**.

The app forecasts modal prices (₹/quintal) for **potato, onion, wheat,
mustard, and paddy** across 51 selected crop–market series, shows 7/14/30-day
forecasts with uncertainty ranges, explains recent environmental conditions
(rainfall, temperature, seasonality, anomalies), compares nearby markets, and
estimates whether selling now or holding is likely to be better after storage,
transport, and spoilage costs. The interface supports **English and Hindi**.

> **Honesty first:** this is decision support, not a price guarantee.
> Forecasts are estimates from historical data, and data freshness differs by
> crop (see [Data freshness](#data-freshness-read-this-first)). Every forecast
> in the API/UI carries its `data_as_of` / origin date.

**Live demo:** https://crop-price-forecasting-india.vercel.app
**API docs:** https://fasal-bhav-api.onrender.com/docs

> Deployed on free tiers (Vercel + Render + Neon), so the first load after
>  idle can take about a minute while the API wakes up.

## Features

- State → crop → mandi selection for 4 states, 5 crops, 36 markets
- Historical modal-price chart with per-series data-as-of labelling
- 7, 14, and 30-day forecasts with 10th–90th percentile uncertainty ranges
- Environmental impact panel: 7/30/90-day rainfall, rainy/heavy-rain days,
  temperature, and heat days from Open-Meteo weather, plus a transparent
  0–100 Climate Stress Index vs same-window earlier years (descriptive,
  non-causal; see [docs/uniqueness-roadmap.md](docs/uniqueness-roadmap.md))
- Sell/hold calculator using quantity, storage cost, transport cost,
  perishability/spoilage, and the forecast range (cautious recommendations)
- Nearby-market comparison ranked by Net Mandi Score (price, distance,
  freshness, 30-day trend, 90-day stability), and by estimated net price
  when the user supplies their own transport cost — transport is never
  invented by the API
- Model metrics endpoint and documented chronological backtest
- English/Hindi toggle, mobile-friendly UI, and an English/Hindi voice
  summary (browser text-to-speech) of price, forecast, climate stress,
  and sell/hold guidance
- Clearly labelled demo fallback if the API is unreachable — sample data is
  never presented as real mandi prices

## Architecture

```mermaid
flowchart LR
    A[Agmarknet via data.gov.in<br/>mandi prices] --> B[ML pipeline<br/>cleaning + features]
    C[Open-Meteo<br/>daily weather] --> B
    B --> D[XGBoost-blend models<br/>7/14/30-day horizons]
    B --> E[(PostgreSQL / SQLite<br/>prices, weather, forecasts, metrics)]
    D --> E
    E --> F[FastAPI backend<br/>Render free tier]
    F --> G[React + Vite frontend<br/>Vercel or Netlify]
    G --> H[Farmer / trader]
```

Production data is seeded from a compact, checksummed export in
`backend/seed/` (~3.1 MB base64-encoded gzip JSON-lines, `*.jsonl.gz.b64`,
kept text-safe so the repository contains only UTF-8 files) into external
PostgreSQL, because
free web-service filesystems are ephemeral and the local SQLite file is
~23 MB. See [docs/deployment.md](docs/deployment.md).

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, Tailwind CSS, Recharts |
| Backend | FastAPI, SQLAlchemy, Pydantic |
| Database | PostgreSQL in production (Neon/Supabase free tier), SQLite locally |
| ML | pandas, NumPy, scikit-learn, XGBoost |
| Price data | Agmarknet (Directorate of Marketing and Inspection) via data.gov.in |
| Weather data | Open-Meteo archive API (ERA5 reanalysis) |
| Deployment | Render (API), Vercel or Netlify (frontend), Neon (Postgres) — free tiers |
| Testing/CI | pytest, Node test runner, GitHub Actions |

## Data freshness (read this first)

There is **no single live date**. Freshness is per crop/series and is exposed
as `data_as_of` in the API and UI.

| Crop | Latest observed price in the current seed | Source |
|---|---|---|
| Potato | 2026-12-03 (most series) | Kaggle Agmarknet extension |
| Onion | 2026-12-03 (most series) | Kaggle Agmarknet extension |
| Wheat | 2026-04-20 | Historical Agmarknet snapshot |
| Mustard | 2026-04-20 | Historical Agmarknet snapshot |
| Paddy | 2026-04-19 (Punjab series end Oct/Nov 2025) | Historical Agmarknet snapshot |

Wheat/mustard/paddy forecasts are therefore forecasts **from their
April-2026 origin dates**, not live December-2026 forecasts. A free
data.gov.in API key (server-side `.env` only) enables official backfill.
Details: [docs/data-freshness-options.md](docs/data-freshness-options.md).

Seed contents: 53,704 daily prices, 91,044 daily weather records,
153 forecasts, and 54 model-metric rows across 51 crop–market series.

## Model and honest results

Direct XGBoost models per horizon predict
`log(price at origin+horizon / price at origin)` from leakage-safe features:
lag/rolling price ratios, calendar/season (Kharif/Rabi/Zaid, monsoon, summer),
and environmental features (7/30/90-day rainfall and temperature, rainy and
heavy-rain days, heat days, lagged growing-season weather, and anomalies vs
2020–2023 normals).

**Key finding:** unshrunk XGBoost was *worse* than a naive last-price baseline
(mandi prices are close to a random walk at these horizons), so the shipped
model blends toward naive:
`predicted = current × exp(0.4 × xgboost_log_ratio)`.

Chronological backtest (3 folds, pooled; full tables in `ml/models/`):

| Horizon | Naive MAPE | XGBoost-blend MAPE | Naive RMSE (₹/q) | Blend RMSE (₹/q) |
|---:|---:|---:|---:|---:|
| 7 days | 6.34% | 6.36% | 238.71 | **228.59** |
| 14 days | 8.50% | 8.54% | 301.56 | **291.68** |
| 30 days | 12.74% | **12.56%** | 403.78 | **386.23** |

The blend roughly matches naive MAPE at 7/14 days, improves RMSE at every
horizon, and improves MAPE at 30 days. Staples (wheat/mustard/paddy,
MSP-influenced) are far more predictable (30-day MAPE ≈ 3.5–4%) than
onion/potato (≈ 15.7–17.7%). Hyperparameters were selected on these backtest
folds, so results are mildly optimistic. See
[docs/ml-pipeline.md](docs/ml-pipeline.md).

## Screenshots

_Screenshots to be added after deployment — see
[docs/screenshots/README.md](docs/screenshots/README.md) for the planned set
(dashboard, environment panel, sell/hold, market comparison, Hindi mobile)._

## Run locally (Windows)

Prerequisites: Python 3.12+, Node.js 22+, Git.

### 1. Backend (PowerShell)

```powershell
cd crop-price-forecasting-india\backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
# Create the local database from the committed seed:
python scripts\seed.py import --if-empty
uvicorn app.main:app --reload
```

API: http://127.0.0.1:8000 · Docs: http://127.0.0.1:8000/docs ·
Health: http://127.0.0.1:8000/health

### 2. Frontend (new PowerShell window)

```powershell
cd crop-price-forecasting-india\frontend
npm install
Copy-Item .env.example .env
npm run dev
```

App: http://localhost:5173

### 3. Tests and build

```powershell
cd backend; pytest tests -q
cd ..\frontend; npm test; npm run build
```

### 4. Rebuild data/models (optional)

Raw/processed data and model artefacts are not committed (size/licence
hygiene). With the audit inputs restored under `data/` (see
[docs/data-audit.md](docs/data-audit.md)):

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r ml\requirements.txt
pip install -r backend\requirements.txt
python ml\src\run_pipeline.py
cd backend
python scripts\seed.py export --database-url sqlite:///./crop_forecast.db
```

## API

Base path `/api/v1`; interactive OpenAPI docs at `/docs` on the backend.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Service status |
| GET | `/api/v1/states` | States |
| GET | `/api/v1/crops` | Crops |
| GET | `/api/v1/markets?state_id=&crop_id=` | Markets (optionally filtered) |
| GET | `/api/v1/prices/history?crop_id=&market_id=` | Price history + `data_as_of` |
| GET | `/api/v1/forecast?crop_id=&market_id=&horizon_days=7\|14\|30` | Forecast + range + origin date |
| GET | `/api/v1/markets/compare?crop_id=&market_id=` | Net Mandi Score ranking; net price only with user-supplied `quantity_quintals` + transport inputs |
| GET | `/api/v1/environment/impact?crop_id=&market_id=` | 7/30/90-day weather windows |
| GET | `/api/v1/environment/climate-stress?crop_id=&market_id=` | Climate Stress Index (optional `window_days` 7–90) |
| POST | `/api/v1/decision/sell-hold` | Sell-now vs hold calculation |
| GET | `/api/v1/model/metrics` | Backtest metrics |

Endpoints never fabricate data: missing forecasts/weather return a structured
501, and unknown crop/market IDs return 404.

## Deployment (free tiers)

Recommended: **Neon Postgres + Render API + Vercel frontend**
(Netlify and Supabase alternatives are documented too).

Step-by-step instructions, environment-variable/CORS checklist, seed
strategy, free-tier limits (cold starts, ephemeral filesystem, database
pausing/expiry), and smoke tests: **[docs/deployment.md](docs/deployment.md)**.

Config in this repo: `render.yaml`, `frontend/vercel.json`, `netlify.toml`,
`.env.example` files, and GitHub Actions CI (`.github/workflows/ci.yml`).

## Data sources, licences, and attribution

- **Mandi prices:** Agmarknet, Directorate of Marketing and Inspection,
  Ministry of Agriculture and Farmers Welfare, Government of India, via
  data.gov.in, under the Government Open Data License – India (GODL-India).
  Historical snapshot via the Hugging Face mirror
  `vignan188/mandi-india-daily-prices-2001-2026`; onion/potato extension via
  Kaggle dataset `adrianmcmahon/india-onion-tomato-potato-mandi-prices`
  (Agmarknet via data.gov.in, GODL-India with attribution).
- **Weather:** Open-Meteo (ERA5 reanalysis), CC BY 4.0. Attribution:
  “Weather data by Open-Meteo.com”.
- The committed seed in `backend/seed/` is derived from the above sources
  and must keep this attribution wherever it is redistributed.

## Limitations

- Wheat/mustard/paddy data ends April 2026 (Punjab paddy Oct/Nov 2025) until
  official data.gov.in backfill is configured.
- The model only modestly improves on a naive baseline; uncertainty ranges
  matter more than point forecasts, especially for onion/potato.
- No arrivals quantity, MSP, fuel-price, or demand features in the current
  source data.
- Weather is gridded ERA5 reanalysis at geocoded market/district coordinates,
  not mandi-level station observations.
- Bihar coverage is thinner outside potato/onion; weak crop–state
  combinations are shown as unavailable rather than forecast anyway.
- Free-tier hosting means cold starts (Render API, Neon compute) and usage
  caps; this is a placement/demo deployment, not production infrastructure.

## Roadmap

- Official data.gov.in backfill + daily current-price ingestion
- What-if weather scenarios (deliberately deferred — see
  [docs/uniqueness-roadmap.md](docs/uniqueness-roadmap.md) for why an honest
  version needs stored origin features and validated transforms)
- Sell-window optimiser
- Price-shock early warning, MSP/seasonal benchmarks
- Model transparency page
- Punjabi interface, alerts/watchlists, arrivals integration

See [docs/uniqueness-roadmap.md](docs/uniqueness-roadmap.md) and
[PROGRESS.md](PROGRESS.md).

## Repository layout

```text
backend/    FastAPI app, tests, seed export/import, committed seed data
frontend/   React + Vite dashboard (English/Hindi)
ml/         Data preparation, feature engineering, training, metrics
docs/       Data audit, freshness options, ML pipeline, deployment, planning
render.yaml Render Blueprint for the API
netlify.toml Netlify alternative for the frontend
```

## Licence

Code licence to be chosen by the repository owner. Data remains under the
source licences above (GODL-India for mandi prices, CC BY 4.0 for weather)
with attribution required.
