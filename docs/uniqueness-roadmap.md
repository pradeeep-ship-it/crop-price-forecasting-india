# Uniqueness Roadmap

Goal: finish the core MVP early if possible, then use remaining time for features that make the project memorable in placements.

## Already differentiating in the MVP
1. Regional focus on UP, Bihar, Haryana, and Punjab.
2. Environmental features: rainfall, temperature, seasonality, anomalies, and climate context.
3. Forecast uncertainty instead of a single false-precision number.
4. Sell/hold guidance using quantity, storage, transport, and perishability.
5. Nearby-market comparison by expected net price, not headline price.
6. English + Hindi, mobile-first farmer/trader experience.
7. Honest backtesting against baselines by crop, market, and horizon.

## Priority enhancements if we finish early

### 1. Climate Stress Index — ✅ Implemented 2026-12-22
A simple 0–100 score for the selected crop-market based on rainfall deficit/excess, heat, temperature anomaly, and season. Show why the score is high or low.

**Placement value:** Product thinking + feature engineering + explainability.

### 2. What-if weather scenario simulator — ⏸ Deferred 2026-12-22 (see below)
Let users test scenarios such as:
- Rainfall 20% higher than normal
- Heatwave for the next 7 days
- Delayed monsoon
- Heavy rain near harvest

Show how the forecast range and sell/hold guidance change, with clear uncertainty.

**Placement value:** Interactive ML, scenario analysis, and a memorable demo.

### 3. Sell Window Optimiser
Instead of only sell today vs hold, recommend the best expected selling window within the next 30 days after storage, spoilage, and transport costs.

**Placement value:** Optimisation logic beyond basic prediction.

### 4. Net Mandi Score — ✅ Implemented 2026-12-22
Rank markets by expected net realisation, distance/transport cost, price trend, volatility, data freshness, and reporting consistency.

**Placement value:** Multi-factor decision system, not just a price table.

### 5. Price Shock Early Warning
Flag unusual price movements or high volatility using rolling statistics and model residuals. Explain possible drivers without claiming certainty.

**Placement value:** Anomaly detection and monitoring concepts.

### 6. MSP and seasonal benchmark comparison
Compare forecast and current modal price with MSP where applicable and with the same season in previous years.

**Placement value:** Indian agricultural domain knowledge.

### 7. Hindi voice explanation — ✅ Implemented 2026-12-22
Read the forecast, weather impact, and sell/hold guidance aloud in Hindi using browser text-to-speech.

**Placement value:** Accessibility and real farmer usability.

### 8. Model transparency page
Show backtest charts, MAE/RMSE/MAPE by horizon, feature importance, data coverage, and known limitations.

**Placement value:** Trust, ML maturity, and interview depth.

## Later enhancements
- Price alerts and watchlists
- Punjabi interface
- Arrivals quantity integration
- District yield/production features
- Satellite vegetation indices such as NDVI
- FPO bulk-sale planner
- WhatsApp access
- LSTM/Transformer benchmark if data and time justify it
- Model drift monitoring and scheduled retraining

## Rule
No uniqueness feature should weaken the core forecast, data honesty, deployment, or demo reliability. A smaller finished product beats a larger unfinished one.

## Implementation status (22 December 2026)

### ✅ Climate Stress Index
- Endpoint: `GET /api/v1/environment/climate-stress?crop_id=&market_id=`
  (optional `window_days` 7–90, default 30), aligned to the crop-market's
  latest observed price date so stale series (wheat/mustard/paddy,
  Apr 2026) do not show newer weather.
- Transparent formula (`backend/app/services/climate.py`): rainfall
  deviation vs the same calendar window in earlier DB years (35 pts;
  normally-dry windows count excess rain only), heat days >40°C + hot
  maximum-temperature anomaly (25), mean-temperature anomaly (20),
  heavy-rain days ≥64.5 mm (20). Season selects the like-for-like
  baseline and is reported as context, adding no points by itself.
  Unavailable components are flagged and the score renormalises over
  the available maximum; confidence reflects record completeness and
  baseline-year count. Bands: low <25, moderate <50, high <75,
  severe ≥75.
- Frontend panel shows score/band, per-component bars with EN/HI detail,
  confidence, baseline years, and non-causal wording in both languages.
- Smoke (real DB): Potato/Aarah 3.7 low as of 2026-12-03, high
  confidence, 6 baseline years; Wheat/Abohar 8.6 low as of 2026-04-20.

### ✅ Net Mandi Score / net comparison
- `GET /api/v1/markets/compare` now accepts user-supplied
  `quantity_quintals`, `transport_cost_per_quintal` (flat) and/or
  `transport_rate_per_quintal_per_km`. Transport is never invented:
  without inputs net fields are null and the note says so.
- With inputs: estimated transport/net price per quintal, net total for
  the quantity, ranked by estimated net price (straight-line distance).
- Score (`backend/app/services/mandi.py`, renormalised over available
  components): price 50 (net when available, else headline — labelled
  `price_basis`), distance 15 (200 km cap), freshness 15 (30-day cap vs
  newest), 30-day trend 10 (−10%→0, +10%→10), 90-day stability 10
  (CV 0→10, CV ≥0.25→0). Component breakdown returned and shown in UI.
- Frontend form for quantity/transport inputs; demo mode recomputes
  sample net prices with the user's inputs and stays labelled sample.
- Smoke (real DB): Potato from Aarah, 20 q, ₹20/q + ₹0.8/q/km ranked
  Sheohar first by net (₹1,281.04/q) despite Aarah's higher score.

### ✅ Hindi voice explanation
- Browser `speechSynthesis` (`frontend/src/lib/voice.js`): EN/HI summary
  of latest price, forecast + range + change, Climate Stress Index, and
  sell/hold guidance when calculated; demo mode is announced as sample
  data; missing pieces are omitted, never invented; non-causal climate
  wording and disclaimer included.
- Prefers hi-IN/en-IN voices when exposed, stop button, speech stops on
  selection/language change and unmount, unsupported browsers show a
  message plus the summary text. Summary text is viewable in a
  collapsible section. Voice availability/quality depends on the
  user's browser/OS — not verified on a real device here.

### ⏸ What-if weather scenario simulator — deferred, deliberately
Artefacts (`ml/models/xgboost_h{7,14,30}.joblib`) and origin features
(`data/processed/origin_frame.parquet`) exist locally, but an honest
simulator is not yet feasible in the deployed API:
1. The model was trained on **past** weather windows ending at the
   forecast origin. Perturbing those features to represent **future**
   scenarios (heatwave next 7 days, delayed monsoon) is a distribution
   shift the model never saw; the output would look precise while
   meaning something different from the scenario label.
2. Origin feature rows are not stored in the app database, and the
   backend would need to ship/load joblib artefacts + a 12 MB parquet
   and map DB crop/market IDs to ML series names — fragile for free
   deployment and not yet designed.
3. Correlated features (rain sums, rainy days, anomalies, lagged
   windows) must move together; perturbing one field creates
   physically impossible weather.
Honest path later: store latest origin features per series in the DB,
define scenario transforms over the full correlated weather-feature
set, validate sensitivity direction/magnitude on backtest origins, and
label output "sensitivity analysis, not a causal forecast". Until then
the Climate Stress Index covers the environmental-explainability goal
without overclaiming.
