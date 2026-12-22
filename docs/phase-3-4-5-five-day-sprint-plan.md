# Five-Day Development Sprint Plan
## Phases 3–5: Technology, Architecture, and Task Breakdown

**Confirmed:** 21 December 2026
**Target:** Working deployed project within five days, by 26 December 2026
**Priority:** Development first; interview preparation afterwards
**Skill level:** Intermediate
**Deployment:** Free tiers only

## 1. Scope decision for five days

To finish in five days, the MVP must be focused and complete rather than broad and unfinished.

### Must have
- Four states: Uttar Pradesh, Bihar, Haryana, Punjab
- Four or five crops selected after a rapid data audit from wheat, paddy, potato, onion, maize, and mustard
- Selected well-reporting markets, not every mandi
- Historical modal-price charts
- 7, 14, and 30-day forecasts with uncertainty range
- Environmental features: rainfall, temperature, seasonality, and weather anomalies
- Environmental impact explanation in the UI
- Sell/hold guidance using quantity, storage cost, transport cost, and perishability
- Nearby/selected-market comparison by expected net price
- English + Hindi interface
- Model metrics, data freshness, tests, deployment, GitHub, and README

### Deferred until after the five-day MVP
- LSTM/Transformer production model
- User accounts and alerts
- Punjabi interface
- Every crop and every mandi
- Trading, payments, and logistics
- Detailed mock-interview preparation

## 2. Environmental and climate design

Weather affects crop prices mainly through expected supply, crop damage, arrivals, transport disruption, storage conditions, and demand. The effect is often delayed: rainfall during sowing or crop growth may affect prices weeks or months later, while heavy rain near harvest or transport can have a faster effect.

### Weather variables
- Daily rainfall / precipitation
- Maximum, minimum, and mean temperature
- Humidity where consistently available
- Rainy-day count
- Heavy-rainfall events
- Heatwave and extreme-temperature indicators

### Engineered environmental features
- Rainfall totals over previous 7, 30, and 90 days
- Average/maximum temperature over previous 7, 30, and 90 days
- Number of rainy days and heavy-rain days in each window
- Temperature and rainfall anomaly versus the historical normal for the same period
- Season indicators: Kharif, Rabi, Zaid, monsoon, summer, winter
- Lagged weather features at crop-relevant delays
- Long-term climate-trend features, such as year and rolling annual temperature/rainfall anomaly, where history is long enough

### Forecast-time weather
- For 7 and 14-day forecasts, use weather-forecast data where available.
- For 30-day forecasts, combine recent observed weather, seasonal normals, and climatology because detailed daily weather forecasts become less reliable.
- Never train with future observed weather as if it would have been known at prediction time. That would be data leakage.

### User-facing environmental impact
The application will show:
- Recent rainfall and temperature for the selected market area
- Whether conditions are hotter/cooler or wetter/drier than normal
- The model's most important environmental drivers, using feature importance or SHAP if time permits
- A plain-language caution that weather is one influence among supply, demand, policy, arrivals, and market conditions; correlation is not proof of causation

### Weather data source
Open-Meteo is the MVP weather source because it provides historical and forecast weather through a simple API without a key for non-commercial use. A live test for Lucknow successfully returned daily maximum/minimum temperature and precipitation for 1–7 December 2026.

IMD gridded data is an authoritative Indian source and a good future enhancement, but its file/API workflow is heavier for a five-day solo MVP.

## 3. Technology stack

| Layer | Selected technology | Why |
|---|---|---|
| Frontend | React + Vite | Industry-relevant, fast development, component-based UI; builds on Pradeep's JavaScript/HTML/CSS |
| Styling | Tailwind CSS | Rapid, consistent, mobile-friendly UI |
| Charts | Recharts | React-friendly historical/forecast/weather charts |
| Backend API | FastAPI (Python) | Fast to build, automatic OpenAPI docs, validation, and direct ML integration |
| ML/data | pandas, NumPy, scikit-learn, XGBoost | Industry-standard tabular ML and evaluation |
| Database | PostgreSQL in production; SQLite for local development/tests | Relational structure fits states/markets/crops/prices/weather; local setup stays simple |
| ORM/migrations | SQLAlchemy; Alembic if time permits | Avoids raw SQL sprawl and supports both databases |
| Price data | Agmarknet via data.gov.in | Official Indian mandi data; free API key required for the main route |
| Weather data | Open-Meteo Archive + Forecast APIs | Free, no key for non-commercial MVP use, historical and forecast variables |
| Testing | pytest + Vitest/React Testing Library where time permits | Backend/API/ML logic first |
| Version control | Git + GitHub | Placement visibility and professional history |
| Frontend deployment | Vercel or Netlify free tier | Simple static deployment |
| Backend deployment | Render or Railway free/available tier, confirmed during deployment | Python API hosting; must account for cold starts and limits |
| Database deployment | Neon or Supabase free PostgreSQL | Managed free PostgreSQL |

### Alternatives rejected for the five-day MVP
- **Node/Express backend:** Good, but would separate the API from Python ML and add integration work.
- **Flask:** Simpler, but FastAPI gives validation and API documentation with little extra cost.
- **Streamlit only:** Fast for a demo, but weaker as a full-stack placement project.
- **LSTM first:** Data-hungry, harder to tune/explain/deploy, and not guaranteed to beat XGBoost on irregular mandi data.
- **MongoDB:** The core data is relational and time-series structured; PostgreSQL is the cleaner fit.

## 4. Architecture

```mermaid
flowchart LR
    A[Agmarknet / data.gov.in] --> B[Price ingestion pipeline]
    C[Open-Meteo weather APIs] --> D[Weather ingestion pipeline]
    B --> E[(PostgreSQL)]
    D --> E
    E --> F[Feature engineering]
    F --> G[Model training and backtesting]
    G --> H[Versioned model artefacts and metrics]
    E --> I[FastAPI backend]
    H --> I
    I --> J[React frontend]
    J --> K[Farmer / trader]
```

### Main components
1. **Ingestion:** Fetch, validate, clean, and standardise price and weather data.
2. **Database:** Store crops, states, districts, markets, daily prices, daily weather, forecasts, and model metrics.
3. **ML pipeline:** Build leakage-safe features, train baselines and XGBoost, backtest by horizon, and save artefacts/metrics.
4. **API:** Serve metadata, history, forecasts, market comparison, environmental impact, and sell/hold calculations.
5. **Frontend:** Mobile-first English/Hindi dashboard with charts and decision-support forms.
6. **Deployment:** Static frontend, Python API, managed PostgreSQL, environment-variable configuration.

## 5. Initial API design

- `GET /health`
- `GET /api/v1/states`
- `GET /api/v1/crops`
- `GET /api/v1/markets?state=&crop=`
- `GET /api/v1/prices/history?crop_id=&market_id=`
- `GET /api/v1/forecast?crop_id=&market_id=&horizon=7|14|30`
- `GET /api/v1/markets/compare?crop_id=&market_id=`
- `GET /api/v1/environment/impact?crop_id=&market_id=`
- `POST /api/v1/decision/sell-hold`
- `GET /api/v1/model/metrics`

## 6. Five-day plan

### Day 1 — 22 December: Data and foundation
- Confirm data.gov.in API access route
- Audit crop/market coverage in the four states
- Select final crops and markets
- Scaffold repository, backend, frontend, database models, and environment configuration
- Build price and weather ingestion prototypes
- Verify one end-to-end data sample

**Exit criteria:** Real price and weather records for at least one crop-market are stored and queryable.

### Day 2 — 23 December: ML pipeline
- Clean and standardise historical data
- Engineer price, seasonal, market, rainfall, temperature, and anomaly features
- Train naive/seasonal baselines and XGBoost models
- Backtest 7, 14, and 30-day horizons
- Save model artefacts, metrics, and feature-importance output

**Exit criteria:** Reproducible training command produces forecasts and honest metrics.

### Day 3 — 24 December: Backend and frontend core
- Implement FastAPI endpoints
- Build React dashboard, filters, history/forecast/weather charts
- Add English/Hindi toggle
- Connect frontend to API with loading, empty, and error states

**Exit criteria:** User can select crop/state/market and view history plus forecast.

### Day 4 — 25 December: Decision features and testing
- Sell/hold calculator
- Nearby-market net-price comparison
- Environmental impact panel
- Backend, API, ML, and frontend tests
- Fix major bugs and polish mobile UI

**Exit criteria:** Complete user journey works locally and core tests pass.

### Day 5 — 26 December: Deployment and documentation
- Deploy database, backend, and frontend on free tiers
- Production smoke tests
- GitHub repository and professional README
- Architecture diagram, screenshots, setup instructions, API docs, model metrics, limitations
- Final demo checklist

**Exit criteria:** Public deployed link works, repository is presentable, and limitations are documented honestly.

## 7. Immediate blockers and decisions

1. **data.gov.in API key:** Pradeep may need to create a free account/key so historical/current Agmarknet data can be fetched through the official API. The key must go in `.env`, never in chat or Git.
2. **Operating system:** Still unknown; needed only for exact local setup commands. Development can begin in the current workspace.
3. **GitHub account:** Needed on Day 5 for repository/deployment; no credentials should be shared in chat.

## 8. Definition of done

The five-day project is done when a farmer/trader can open the deployed app, choose a crop and market in the four states, see historical prices, weather context, 7/14/30-day forecasts with uncertainty, compare markets, receive cautious sell/hold guidance, and understand the model's limitations — and when Pradeep has a clean GitHub repository documenting how it was built.
