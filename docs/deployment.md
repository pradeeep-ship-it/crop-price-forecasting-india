# Deployment and GitHub Guide (Free Tiers)

**Status:** Prepared, not yet deployed. No accounts, pushes, or deployments
have been performed from this repository yet.
**Recommended stack:** Neon Postgres (data) + Render (FastAPI) + Vercel
(frontend). Netlify and Supabase are documented alternatives.
**Owner accounts required:** GitHub (`pradeeep-ship-it`), Neon, Render, Vercel
(or Netlify), and optionally data.gov.in for fresher official prices.

## 1. Why the seed strategy matters

- Local SQLite database: **~23 MB**, 53,704 prices + 91,044 weather rows +
  153 forecasts + 54 metric rows.
- Render free web services have an **ephemeral filesystem**: local file
  changes are lost on redeploy/restart/spin-down, and free services spin
  down after 15 minutes without traffic (about a minute to wake).
  Source: https://render.com/docs/faq
- Render's own free Postgres expires after 30 days, so it is **not** used
  for this project's data.

Options considered:

| Option | Verdict |
|---|---|
| Commit `crop_forecast.db` (23 MB binary) | Rejected: binary churn in git, still lost on ephemeral filesystem unless copied at startup, hard to review |
| GitHub Release asset downloaded at startup | Workable, but adds a download dependency and release-management step for every data refresh |
| Re-run full ML pipeline on the host | Rejected: raw data is not in git, training is heavy for free tiers, slow cold starts |
| **Compact seed export/import (chosen)** | `backend/seed/*.jsonl.gz.b64` (~3.1 MB, checksummed) committed to git; imported once into external Postgres; start command re-checks with `--if-empty` |

The seed files are base64 text wrapping the exact gzip JSON-lines bytes
(`*.jsonl.gz.b64`). This keeps every file in the repository valid UTF-8
text — some publishing/tooling paths only accept text files — at the cost
of ~33% larger seed files (2.3 MB of gzip becomes ~3.1 MB encoded). The
manifest checksums are computed over the decoded gzip bytes, so integrity
verification is unchanged, and `seed.py` import/verify also accept plain
`.jsonl.gz` files (`export --encoding gzip` writes that form instead).

The seed import was verified locally: fresh SQLite import of all
145,028 rows in ~4.4 seconds, second `--if-empty` run is a no-op, and the
API serves states/crops/metrics from the imported database.

Seed commands (from `backend/`):

```powershell
# Verify checksums/row counts (also runs in CI)
python scripts\seed.py verify

# Export after retraining/backfill (updates backend\seed\ + manifest.json)
python scripts\seed.py export --database-url sqlite:///./crop_forecast.db

# Import into a new database (refuses non-empty DBs without --replace)
$env:DATABASE_URL = "postgresql://<user>:<password>@<host>/<db>?sslmode=require"
python scripts\seed.py import --if-empty
```

## 2. Free-tier constraints to design around

Checked December 2026; re-check before deploying because free plans change.

| Service | Free constraints that matter here | Design response |
|---|---|---|
| Render web service | Spins down after 15 min idle (~1 min wake), 750 free instance-hours/month/workspace, ephemeral filesystem, no persistent disk on free plan | Stateless API; data in Neon; seed `--if-empty` on start; warn demo viewers about first-load delay; do not ping-keep-alive around the clock (burns the 750 hours) |
| Render Postgres | 1 GB, expires 30 days after creation | **Do not use** for this project |
| Neon Postgres | 1 GB storage/project, 100 CU-hours/month, 5 GB egress, compute scales to zero after 5 min idle and wakes on query. Source: https://neon.com/docs/introduction/plans | Seed is ~23 MB as SQLite and far below 1 GB in Postgres; first query after idle is slower; usage is tiny for a demo |
| Supabase (alternative) | 500 MB database, 2 active free projects, projects pause after 1 week of inactivity. Source: https://supabase.com/kb/faqs/platform/database-only-cost | Viable, but pausing is worse for a placement demo link than Neon scale-to-zero; prefer Neon |
| Vercel Hobby | Personal/non-commercial use, usage caps, limited deployment retention | Fine for a placement demo; static Vite build only; no secrets in frontend env vars |
| Netlify (alternative) | Credit-based free plan; Vite build `npm run build`, publish `dist`. Source: https://docs.Netlify.com/build/frameworks/framework-setup-guides/vite/ | `netlify.toml` is ready if Vercel is not preferred; choose one frontend host only |

Backend runtime dependencies were slimmed (`backend/requirements.txt` no
longer installs pandas/scikit-learn/XGBoost) so Render builds are smaller and
faster; ML dependencies remain in `ml/requirements.txt`.

## 3. Environment variables and CORS checklist

### Render (backend) — set in dashboard, never in git

| Variable | Value |
|---|---|
| `DATABASE_URL` | Neon connection string, e.g. `postgresql://<user>:<password>@<host>/<db>?sslmode=require` |
| `ENVIRONMENT` | `production` |
| `AUTO_CREATE_TABLES` | `false` (seed script creates tables) |
| `CORS_ORIGINS` | Exact frontend origin, no trailing slash, e.g. `https://fasal-bhav.vercel.app`. Add preview origins only if needed, comma-separated |
| `DATA_GOV_IN_API_KEY` | Optional; only for future official backfill/live ingestion. Server-side only |
| `PYTHON_VERSION` | `3.12` (already in `render.yaml`) |

### Vercel/Netlify (frontend) — build-time, public

| Variable | Value |
|---|---|
| `VITE_API_BASE_URL` | Render API origin, no trailing slash, e.g. `https://fasal-bhav-api.onrender.com` |

Rules:

- Never put `DATABASE_URL`, `DATA_GOV_IN_API_KEY`, or any secret in a
  `VITE_*` variable — Vite embeds them in the public JavaScript bundle.
- Changing `VITE_API_BASE_URL` requires a frontend redeploy.
- Changing `CORS_ORIGINS` requires a backend redeploy/restart.
- CORS failures in the browser almost always mean the frontend origin in
  `CORS_ORIGINS` does not exactly match (scheme + host, no trailing slash).

## 4. Deployment order (avoids the URL chicken-and-egg problem)

### Step 0 — GitHub repository (Pradeep approves first)

Suggested repository: `pradeeep-ship-it/crop-price-forecasting-india`,
public for placement visibility (private also works with Render/Vercel).
Suggested description: “ML-based crop price forecasting and sell/hold
decision support for farmers and traders in UP, Bihar, Haryana, and Punjab
(FastAPI + React + XGBoost).”

Windows PowerShell, from the project root, **after approval**:

```powershell
git init -b main
git add .
git status
git commit -m "Initial commit: Fasal Bhav crop price forecasting MVP"
git remote add origin https://github.com/pradeeep-ship-it/crop-price-forecasting-india.git
git push -u origin main
```

Before committing, confirm `git status` does **not** list `.env`, `data/`,
`*.db`, `.venv/`, `node_modules/`, or `*.joblib` files. The `.gitignore`
already excludes them; `backend/seed/*.jsonl.gz.b64` and `ml/models/*.csv|json`
are intentionally included.

### Step 1 — Neon Postgres

1. Create a free Neon project (region close to users, e.g. Mumbai/Singapore
   if offered).
2. Copy the connection string. Keep it only in Render's environment
   settings (and optionally your local `backend/.env` for a manual seed).
3. Optional manual seed from Windows (otherwise Render's start command does
   it on first boot):

```powershell
cd backend
$env:DATABASE_URL = "postgresql://<user>:<password>@<host>/<db>?sslmode=require"
python scripts\seed.py import --if-empty
```

### Step 2 — Render API

1. Render Dashboard → New → Blueprint → select the GitHub repository.
   `render.yaml` defines the free web service (`rootDir: backend`,
   health check `/health`).
2. Fill `DATABASE_URL` and a temporary `CORS_ORIGINS`
   (e.g. `http://localhost:5173`) when prompted; leave
   `DATA_GOV_IN_API_KEY` blank for now.
3. Deploy and note the API URL, e.g. `https://fasal-bhav-api.onrender.com`.
4. Smoke test (first request may take ~1 minute while the free service and
   Neon compute wake):

```powershell
curl https://<your-api>.onrender.com/health
curl https://<your-api>.onrender.com/api/v1/states
curl https://<your-api>.onrender.com/api/v1/crops
```

`/health` does not touch the database, so also check `/api/v1/states`
returns 4 states — that proves seeding worked.

### Step 3 — Vercel frontend

1. Import the same GitHub repository in Vercel.
2. Set **Root Directory** to `frontend` (`frontend/vercel.json` already
   sets the Vite build/output and SPA rewrite).
3. Add environment variable `VITE_API_BASE_URL=https://<your-api>.onrender.com`
   for Production (and Preview if desired).
4. Deploy and note the frontend URL.

Netlify alternative: import the repo, keep the root directory as the repo
root (`netlify.toml` sets `base = "frontend"`), and set the same
`VITE_API_BASE_URL` variable.

### Step 4 — Close the CORS loop

1. In Render, set `CORS_ORIGINS` to the exact frontend origin
   (e.g. `https://fasal-bhav.vercel.app`).
2. Redeploy/restart the Render service.
3. Open the frontend, select a state/crop/mandi, and confirm live data
   loads (not demo mode), forecasts show `data_as_of`, and the browser
   console has no CORS errors.
4. Add the live demo + API docs links to the root `README.md`, add
   screenshots to `docs/screenshots/`, commit, and push.

## 5. Updating data in production

1. Backfill/retrain locally (official data.gov.in key in local `.env` only).
2. Re-export the seed: `python scripts\seed.py export ...` from `backend/`.
3. Review the manifest diff (row counts, checksums, freshness dates).
4. Commit and push; Render redeploys, but `--if-empty` will **not** overwrite
   existing Neon data.
5. To refresh production data deliberately, run the import manually with
   `--replace` against Neon, or truncate/reseed in a maintenance window.
   Never automate `--replace` in the start command.

## 6. Rollback and troubleshooting

- **Frontend broken after deploy:** redeploy the previous Vercel/Netlify
  deployment from the dashboard; check `VITE_API_BASE_URL` first.
- **API 500 / empty catalog:** check Render logs for seed import output;
  verify `DATABASE_URL` and that `/api/v1/states` returns 4 rows.
- **CORS error:** exact origin mismatch — fix `CORS_ORIGINS`, restart API.
- **Slow first load:** expected on free tiers (Render spin-up + Neon wake).
  Open the API `/health` URL a minute before a placement demo.
- **Demo mode in UI:** frontend cannot reach the API, or the catalog is
  empty; check API URL, CORS, and seeding before blaming the frontend.
- **Data looks old for wheat/mustard/paddy:** expected until data.gov.in
  backfill; the UI/API `data_as_of` dates are the source of truth.

## 7. What Pradeep must approve/do

Nothing below has been done yet; each step needs Pradeep's account/approval:

1. Approve creating the GitHub repository (name + public/private) and the
   first commit/push from Windows.
2. Create/sign in to Neon, Render, and Vercel (or Netlify) accounts and
   connect them to the GitHub repository.
3. Create the Neon project and paste its connection string into Render's
   environment settings (never into chat or git).
4. Approve the Render Blueprint deployment and Vercel/Netlify deployment
   (free plans; confirm no paid add-ons are selected).
5. Optionally create a free data.gov.in API key for official price backfill
   and store it only in local `.env` / Render environment settings.
6. After deployment, approve adding live links/screenshots to the README.
