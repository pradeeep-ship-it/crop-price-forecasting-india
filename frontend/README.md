# Fasal Bhav — Frontend

React + Vite + Tailwind CSS dashboard for crop price forecasting in Uttar Pradesh, Bihar, Haryana, and Punjab. Features English/Hindi toggle, state/crop/mandi filters, 7/14/30-day forecasts, environmental impact panel, sell/hold calculator, and nearby-market comparison.

## Run locally (Windows / macOS / Linux)

```bash
cd frontend
npm install
Copy-Item .env.example .env   # Windows PowerShell; use cp on macOS/Linux
npm run dev
```

Open http://localhost:5173. The backend is expected at `VITE_API_BASE_URL` (default `http://localhost:8000`).

If the backend is unreachable, the UI enters a clearly-labelled **demo mode with sample data** — sample prices are never presented as real mandi prices.

## Scripts

- `npm run dev` — development server
- `npm run build` — production build to `dist/`
- `npm run lint` — oxlint
- `npm test` — Node tests for demo-data helpers

## API contract expected

- `GET /health`
- `GET /api/v1/states`, `GET /api/v1/crops`
- `GET /api/v1/markets?state_id=&crop_id=`
- `GET /api/v1/prices/history?crop_id=&market_id=`
- `GET /api/v1/forecast?crop_id=&market_id=&horizon_days=7|14|30`
- `GET /api/v1/markets/compare?crop_id=&market_id=`
- `GET /api/v1/environment/impact?crop_id=&market_id=`
- `POST /api/v1/decision/sell-hold`
- `GET /api/v1/model/metrics`

Responses may be plain arrays or `{ items | data | results | points: [...] }` envelopes; field aliases (e.g. `modal_price`/`price`, `predicted_price`/`forecast_price`, `lower_bound`/`lower`) are normalised in `src/lib/api.js`.

## Deployment

Vercel: set Root Directory to `frontend` and `VITE_API_BASE_URL` to the
Render API origin. Netlify alternative uses the root `netlify.toml`.
Full guide: `../docs/deployment.md`.
