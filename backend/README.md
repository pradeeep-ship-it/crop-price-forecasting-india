# Backend — Crop Price Forecasting API

FastAPI + SQLAlchemy foundation for the crop price forecasting MVP
(Uttar Pradesh, Bihar, Haryana, Punjab). Prices are INR per quintal;
modal price is the forecast target.

## Run locally (Windows PowerShell)

```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env   # then edit .env locally; never commit it
# Create/populate the local database from the committed seed (~3.1 MB):
python scripts\seed.py import --if-empty
uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000/docs and http://127.0.0.1:8000/health.

On macOS/Linux use `python3 -m venv .venv`, `source .venv/bin/activate`,
and `cp .env.example .env`.

## Tests

```powershell
pytest tests -q
```

## API contract (v1)

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | Service status |
| GET | `/api/v1/states` | Seeded catalog (4 states) |
| GET | `/api/v1/crops` | Seeded catalog (5 crops) |
| GET | `/api/v1/markets?state_id=&district_id=&crop_id=` | `crop_id` filters to markets with price records |
| GET | `/api/v1/prices/history?crop_id=&market_id=&start_date=&end_date=` | 404 for unknown crop/market; empty `prices` if none ingested |
| GET | `/api/v1/forecast?crop_id=&market_id=&horizon_days=7\|14\|30` | Structured 501 `forecast_not_available` until a model writes forecasts |
| GET | `/api/v1/markets/compare?crop_id=&market_id=&same_state_only=true` | Latest modal price per market + distance from reference |
| GET | `/api/v1/environment/impact?crop_id=&market_id=` | 7/30/90-day rainfall/temperature windows; 501 until weather is ingested; `feature_importance` empty until a model is trained |
| POST | `/api/v1/decision/sell-hold` | Calculation over supplied inputs; see below |
| GET | `/api/v1/model/metrics?crop_id=&horizon_days=` | Empty list until backtesting records metrics |

No endpoint fabricates prices, forecasts, weather, or metrics.

### Sell/hold request

Required: `quantity_quintals`, `current_price_per_quintal`,
`forecast_price_per_quintal`, `days_to_hold` (1–90).
Optional: `forecast_lower_per_quintal` + `forecast_upper_per_quintal`
(must be supplied together), `storage_cost_per_quintal_per_day`,
`transport_cost_now_total`, `transport_cost_later_total` (defaults to
transport now), `perishability` (`low`/`medium`/`high`), and
`spoilage_percent_per_day` (overrides the perishability default).

Response includes sell-now vs hold revenue (expected/lower/upper),
net gain, storage/transport totals, remaining quantity after assumed
spoilage, break-even forecast price, warnings, and a cautious
recommendation: `sell_now`, `lean_sell_now`, `uncertain`, or
`hold_may_be_beneficial`. Holding is only suggested when even the
cautious end of the forecast range clears costs by >2% of sell-now revenue.

## Layout

- `app/core/config.py` — settings from environment variables
- `app/db/models.py` — states, districts, markets, crops, daily prices,
  daily weather, forecasts, model metrics
- `app/db/session.py` — engine/session; tables are not auto-created
  unless `AUTO_CREATE_TABLES=true` (local bootstrap only)
- `app/api/` — catalog, market-data, and decision routers
- `app/schemas/api.py` — request/response validation
- `app/services/decision.py` — pure sell/hold calculation
- `app/services/weather.py` — Open-Meteo client (stdlib only)

## Production seed and deployment

`scripts/seed.py` exports/imports the compact checksummed seed in `seed/`
(base64-encoded gzip JSON-lines, `*.jsonl.gz.b64`, ~3.1 MB; plain
`.jsonl.gz` is also accepted on import) so production data can live in external
PostgreSQL (Neon recommended) instead of an ephemeral free-tier filesystem.
Render start command: `python scripts/seed.py import --if-empty && uvicorn
app.main:app --host 0.0.0.0 --port $PORT`. Full guide: `../docs/deployment.md`.

Runtime dependencies in `requirements.txt` are API-only; ML training
dependencies are in `../ml/requirements.txt`.
