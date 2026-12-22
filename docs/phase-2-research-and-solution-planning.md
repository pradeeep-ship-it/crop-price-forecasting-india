# Crop Price Forecasting for Indian Farmers
## Phase 2 — Research and Solution Planning

**Status:** Draft for discussion with Pradeep
**Date:** 21 December 2026
**Purpose:** Placement-focused, solo, free-deployment project
**Priority states:** Uttar Pradesh, Bihar, Haryana, and Punjab
**Users:** Farmers and traders

## 1. Confirmed direction

The project will forecast mandi prices for selected crops and markets in Uttar Pradesh, Bihar, Haryana, and Punjab. It will provide 7-day, 14-day, and 30-day forecast views where validation supports them, cautious sell/hold guidance, and nearby-market comparison.

This is a decision-support product, not a price guarantee or trading platform.

## 2. Existing solutions and what we can learn

### Agmarknet
Agmarknet is the Government of India's agricultural marketing information network. Mandis report commodity prices, commonly minimum, maximum, and modal prices in rupees per quintal, together with state, district, market, commodity, variety, grade, and arrival date. Data is republished through data.gov.in under the Government Open Data License – India.

**Strengths**
- Official and legally reusable source
- Market-level detail
- Broad commodity and mandi coverage
- Suitable foundation for historical analysis and model training

**Limitations for our users**
- Primarily reports observed prices rather than a personalised forecast
- Raw tables and filters can be difficult for farmers to interpret
- Data quality, reporting gaps, and changing market names must be handled
- It does not by itself answer: “Should I sell now, wait, or go to another mandi after transport and storage costs?”

### e-NAM
e-NAM is an online agricultural trading platform connecting participating regulated markets. It provides market information and supports trading-related activities such as price discovery and electronic payments in participating mandis.

**Strengths**
- Official platform
- Market information and trading ecosystem
- Nearby-market price visibility

**Limitations for our project**
- Focused on participating markets and trading workflows
- Not primarily an explainable ML forecasting and sell/hold decision-support tool
- Integrating trading would greatly increase scope, compliance, and operational complexity

### General mandi-price websites and apps
Many products present today's mandi prices, trends, and market comparisons.

**Common limitations**
- Current-price display without a validated forecast
- A single predicted number without uncertainty
- Little explanation of model accuracy or limitations
- Generic all-India coverage rather than a focused regional decision workflow
- Sell/hold advice that ignores quantity, transport, storage, and spoilage

### Research and student projects
Published Indian crop-price projects commonly compare models such as Linear Regression, Random Forest, XGBoost, ARIMA, Prophet, and LSTM using historical mandi prices plus seasonal, weather, arrival, or supply-related features.

**Lesson for us:** Model choice must be earned through time-aware backtesting. A fashionable model such as LSTM is not automatically better, especially with irregular, sparse mandi data. For a placement project, a rigorous comparison against baselines is more impressive than blindly claiming “AI-powered” accuracy.

## 3. Opportunity and unique selling points

Our differentiation will be the complete decision workflow:

1. **Regional focus:** Selected markets in UP, Bihar, Haryana, and Punjab.
2. **Forecast plus uncertainty:** Show a range and confidence language, not false precision.
3. **Sell/hold guidance:** Compare expected price movement with user-entered quantity, storage cost, transport cost, and crop perishability.
4. **Nearby-market net comparison:** Rank markets by expected net realisation, not headline price alone, where distance/cost inputs are available.
5. **Explainability:** Show recent trend, seasonality, arrivals or other available drivers in plain language.
6. **Farmer-friendly language:** English with a proposed Hindi toggle; simple labels and mobile-first design.
7. **Honest ML evaluation:** Backtesting by crop, market, and horizon against simple baselines; publish MAE/RMSE/MAPE and limitations.
8. **Placement-ready engineering:** Clean architecture, APIs, database design, tests, deployment, documentation, and reproducible ML pipeline.

## 4. Candidate crops

Candidate pool for the data-coverage audit:

- Wheat
- Paddy
- Potato
- Onion
- Maize
- Mustard

Rationale: the pool mixes major regional staples, a perishable and volatile vegetable group, and commercially important crops. The final MVP should select four or five crops based on:

- Reporting consistency in the four states
- Length and completeness of history
- Number of usable markets
- Price variability and usefulness of forecasting
- Variety/grade consistency

We will not force a crop into the MVP if its data is too sparse or inconsistent. That decision, supported by a data audit, is itself good engineering and interview material.

## 5. Technical approaches compared

### Approach A — Statistical forecasting only
Examples: moving average, exponential smoothing, ARIMA/SARIMA, Prophet-style seasonal models.

**Advantages**
- Easier to explain
- Works as a strong baseline
- Lower compute requirements
- Good for stable seasonal series

**Disadvantages**
- Separate models for many crop-market series can become hard to manage
- Limited use of external features such as arrivals, weather, and nearby-market prices
- May struggle with abrupt changes and non-linear interactions

**Role in our project:** Mandatory baseline. Any ML model must beat it in backtesting to justify itself.

### Approach B — Gradient-boosted trees with engineered time-series features
Examples: XGBoost or LightGBM using lag prices, rolling means/volatility, calendar and seasonal features, market/crop identity, arrivals where available, and nearby-market aggregates.

**Advantages**
- Strong performance on structured/tabular data
- Handles non-linear relationships and feature interactions
- Faster and cheaper to train/serve than deep learning on free tiers
- Feature-importance and explanation methods are available
- One global model per crop, or carefully designed grouped models, can learn across markets

**Disadvantages**
- Requires careful feature engineering to prevent leakage
- Multi-day forecasting needs a deliberate strategy: direct models per horizon, recursive forecasting, or a hybrid
- Less naturally sequential than LSTM
- Prediction intervals require an additional method, such as quantile models or residual-based intervals

**Role in our project:** Recommended primary ML approach, subject to backtesting.

### Approach C — Deep learning sequence model
Examples: LSTM or temporal Transformer.

**Advantages**
- Learns sequential patterns directly
- Can model long-range dependencies
- Strong interview talking point when used appropriately

**Disadvantages**
- Needs more clean, regular data
- Harder to tune, explain, reproduce, and deploy on free tiers
- Risk of overfitting sparse mandi series
- Longer training and more operational complexity for a solo project

**Role in our project:** Optional experiment after the core product works. Include only if it improves validated results or provides a clearly documented comparison.

### Approach D — Hybrid decision-support system
Combine the best validated forecasting model with:

- Statistical baselines
- Forecast uncertainty
- Sell/hold rules using costs and perishability
- Nearby-market net-price comparison
- Plain-language explanations

**Advantages**
- Solves the user's actual decision problem
- Differentiates the project from a generic price-prediction demo
- Demonstrates product thinking as well as ML

**Disadvantages**
- More moving parts
- Guidance must be carefully worded and tested so it does not overclaim

**Role in our project:** Recommended overall solution.

## 6. Recommended solution

Build a mobile-friendly web application backed by a reproducible data and ML pipeline:

1. Ingest official mandi price data from Agmarknet/data.gov.in or another legally usable source confirmed during the data audit.
2. Clean and standardise state, district, market, commodity, variety, grade, date, and modal price.
3. Audit coverage and select the final crops and well-reporting markets.
4. Engineer leakage-safe lag, rolling, seasonal, and market features.
5. Compare baselines and ML models with chronological backtesting by horizon.
6. Serve the selected model's forecasts through an API.
7. Present historical prices, 7/14/30-day forecasts, uncertainty, trend, and explanations.
8. Let users enter quantity, storage cost, and transport cost to receive cautious sell/hold guidance.
9. Compare nearby or selected markets using expected net realisation.
10. Track data freshness, model version, and evaluation metrics.

Technology selection is deliberately deferred to Phase 3.

## 7. Feasibility analysis

### Technical feasibility: High, with data risk
Pradeep already knows Python, JavaScript, ML, databases, HTML, and CSS. The main uncertainty is not building screens; it is obtaining sufficiently complete historical data for the selected crop-market combinations and keeping it updated within free-tier limits.

### Data feasibility: Medium until audited
Official mandi data exists, but historical access, API limits, missing reports, renamed markets, and variety inconsistencies must be verified before final crop/market selection.

### Operational feasibility: Medium
Free deployment can work for a placement demo, but cold starts, storage limits, scheduled jobs, and model-serving memory must shape the architecture in Phase 3.

### User feasibility: High if kept simple
Farmers and traders need fast answers: current price, forecast direction, likely range, best nearby market, and what waiting may cost. Detailed charts and metrics should support, not bury, that answer.

## 8. Risk analysis

| Risk | Impact | Mitigation |
|---|---|---|
| Historical data is incomplete or hard to access | High | Audit sources early; select crops/markets by coverage; keep a reproducible local dataset snapshot |
| Forecast accuracy is poor for some crops/horizons | High | Baselines, backtesting, uncertainty ranges, horizon-specific metrics, and honest limitations |
| Data leakage inflates results | High | Chronological splits, lag-only features, pipeline tests, and documented validation design |
| Too many states/crops/markets for a solo project | High | Focused MVP, selected markets, candidate-crop audit, staged enhancements |
| Sell/hold guidance is misunderstood as a guarantee | High | Cautious wording, cost inputs, uncertainty, and visible disclaimer |
| Free hosting limits or cold starts | Medium | Lightweight model serving, caching/precomputed forecasts, architecture chosen for free tiers |
| Market names and varieties change | Medium | Canonical mapping tables and data-quality checks |
| Weather/arrival features are unavailable | Medium | MVP must work on price history and seasonality; add external features only when reliable |
| Scope creep into trading/payments | Medium | Explicit out-of-scope list; decision support only |

## 9. Execution strategy

1. **Data first:** Audit source access and coverage before committing to final crops/markets.
2. **Baseline before complexity:** Establish naive/seasonal/statistical baselines.
3. **MVP before enhancements:** One complete user journey beats many half-finished features.
4. **Vertical slices:** Build and test small end-to-end modules rather than isolated layers for weeks.
5. **Interview evidence:** Record decisions, trade-offs, metrics, failures, and fixes as we go.
6. **Free-tier aware:** Prefer lightweight services and precomputation where appropriate.
7. **No fabricated claims:** Resume and README metrics will come only from actual backtests and deployment.

## 10. Proposed MVP scope

### Must have
- Selected crops and markets across UP, Bihar, Haryana, and Punjab
- Historical modal-price chart
- 7-day, 14-day, and 30-day forecast views, subject to validation
- Forecast range/uncertainty and trend
- Nearby/selected-market comparison
- Sell/hold guidance using quantity, storage, transport, and perishability inputs
- Data freshness and model-performance display
- English interface with Hindi toggle, to confirm
- Deployed web application, tests, GitHub, and documentation

### Important after MVP
- Saved preferences or watchlists
- Price alerts
- Weather and arrivals features, if reliable data is available
- Punjabi language support
- Admin retraining dashboard

### Future enhancements
- LSTM/Transformer comparison at larger scale
- More crops, states, and markets
- FPO-level planning
- WhatsApp or voice-based access

## 11. Decisions to confirm before Phase 3

1. Do you agree with the candidate crop pool — wheat, paddy, potato, onion, maize, and mustard — and selecting the final four or five after a data audit?
2. Do you agree with English + Hindi for the MVP?
3. For sell/hold guidance, are you comfortable asking the user for quantity, storage cost per day, and transport cost? This makes the guidance much more meaningful.
4. What operating system do you use, and roughly how confident are you in Python, JavaScript, ML, and databases: beginner, intermediate, or advanced?
5. Is there a placement deadline or target completion date?

## 12. Phase 2 conclusion

The recommended project is a **regional, explainable, decision-support system**, not merely a crop-price prediction page. Its strength for placements will come from the combination of real official data, rigorous time-series validation, useful sell/hold and market-comparison logic, full-stack engineering, free deployment, and clear documentation.

**Next step:** Confirm the five decisions above, then move to Phase 3 — technology stack selection.
