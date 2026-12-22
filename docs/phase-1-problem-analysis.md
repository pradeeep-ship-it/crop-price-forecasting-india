# Crop Price Forecasting for Indian Farmers
## Phase 1 — Problem Understanding and Analysis

**Status:** Draft for discussion with Pradeep
**Date:** 21 December 2026
**Region:** India

## 1. Problem in simple language

A farmer harvests a crop and must decide **when and where to sell it**. If the farmer sells today, the price may rise next week. If the farmer waits, the price may fall, the crop may spoil, or storage and transport costs may increase.

Today, many farmers depend on local information, traders, previous experience, or the price visible on one particular day. This project will use historical market prices and relevant influencing factors to forecast likely future prices, show the trend and uncertainty, and help the farmer make a more informed selling decision.

> The system will support a decision; it cannot guarantee a future market price.

## 2. Real-world problem

Agricultural prices in India can change because of:

- Seasonality and harvest cycles
- Crop arrivals and available supply in a mandi
- Weather, rainfall, temperature, drought, floods, and crop damage
- Market demand and festivals
- Minimum Support Price (MSP) and government policy
- Fuel and transportation costs
- Storage capacity and perishability
- Prices in nearby markets
- Imports, exports, and wider commodity-market conditions

The same crop can have different prices across states, districts, markets, varieties, and grades. A useful forecast therefore needs to be specific to at least the **crop, market/location, and time horizon**.

## 3. Target users and stakeholders

### Primary users
- Farmers deciding when and where to sell produce
- Farmer Producer Organisations (FPOs) planning collective sales

### Secondary users
- Agricultural extension officers and advisers
- Traders and procurement teams
- Researchers and students studying agricultural markets
- Administrators who maintain data and models

### Stakeholders
- Farmers and FPOs
- Mandi/market authorities and data providers
- Agricultural departments and advisers
- The development team maintaining data, models, and the application

## 4. Why this solution is required

- Better timing may improve the price a farmer receives.
- Comparing nearby markets may reveal a better selling location after transport costs.
- A visible trend is easier to understand than raw historical tables.
- A forecast range communicates uncertainty better than one falsely precise number.
- Historical analysis can reveal seasonal patterns that are difficult to notice manually.

## 5. Major challenges

1. **Data availability and quality:** Missing dates, duplicate records, inconsistent crop or market names, and different units.
2. **Price definition:** Minimum, maximum, and modal prices mean different things. The project must define which price it predicts, normally modal price in rupees per quintal.
3. **Local variation:** A national average may not help a farmer selling in a particular mandi.
4. **External shocks:** Policy changes, extreme weather, and sudden supply changes may not follow historical patterns.
5. **Forecast horizon:** Short-term forecasts are generally more dependable than long-term forecasts.
6. **Data leakage:** Future information must not accidentally be used while training or evaluating a model.
7. **Trust and explainability:** Users need to know what influenced a forecast and how uncertain it is.
8. **Usability:** The interface should work well on mobile devices and use simple language; regional-language support may be important.
9. **Perishability and costs:** “Wait for a higher price” is not always good advice if storage, spoilage, interest, or transport costs exceed the expected gain.

## 6. Expected outcome

The completed system should allow a user to select a crop and market, view historical prices, receive a forecast for an agreed horizon, understand the expected trend and uncertainty, and compare relevant markets where data permits.

A provisional MVP outcome is:

- A small, well-chosen set of crops and markets rather than weak coverage of all India
- Historical price visualisation
- Short-term price forecasting
- Forecast confidence/range and model-performance information
- A cautious sell/hold or market-comparison insight, clearly labelled as decision support
- A deployed, documented, interview-ready application

The exact MVP will be finalised after the clarification discussion.

## 7. Functional requirements

### Core
- FR-01: Select crop/commodity.
- FR-02: Select state, district, and/or market, depending on data availability.
- FR-03: View historical prices over selectable periods.
- FR-04: Generate a forecast for the agreed horizon.
- FR-05: Display forecast values with dates and units.
- FR-06: Display trend direction and a forecast range/confidence interval where the selected model supports it.
- FR-07: Show recent price, arrivals, and other available market indicators.
- FR-08: Compare prices across selected markets, if reliable data is available.
- FR-09: Explain major factors or seasonal patterns in plain language.
- FR-10: Show when the data and model were last updated.

### Supporting
- FR-11: Search and filter crops and markets.
- FR-12: Download or export a forecast/report.
- FR-13: User registration and saved preferences, only if needed for the agreed scope.
- FR-14: Price alerts, only if notification infrastructure is in scope.
- FR-15: Administrator data import, validation, and model retraining workflow.
- FR-16: Display model evaluation metrics and limitations.

## 8. Non-functional requirements

- **Accuracy:** Evaluate with time-aware validation using metrics such as MAE, RMSE, and MAPE; compare against simple baselines.
- **Performance:** Common pages and forecast requests should respond quickly; expensive training should not block user requests.
- **Usability:** Mobile-friendly, readable charts, clear units, and simple language.
- **Accessibility:** Sufficient contrast, keyboard-accessible controls, and text alternatives for key chart insights.
- **Reliability:** Handle missing data and unavailable external sources gracefully.
- **Security:** Validate inputs, protect secrets, hash passwords if authentication is included, and restrict administrator functions.
- **Scalability:** Separate data processing, model inference, API, and frontend responsibilities so each can evolve.
- **Maintainability:** Modular code, configuration through environment variables, tests, and documentation.
- **Reproducibility:** Version datasets, preprocessing steps, model artefacts, and evaluation results.
- **Transparency:** Show data source, freshness, forecast horizon, uncertainty, and limitations.

## 9. Provisional scope

### In scope for discussion
- Indian crop/mandi price data
- Historical analysis and visualisation
- ML-based price forecasting
- Crop and market selection
- Forecast trend, range, and explanation
- Web application and deployment
- Testing, documentation, GitHub, and interview preparation

### Potentially out of scope for the MVP
- Guaranteeing prices or providing financial advice
- Direct buying/selling or payments
- Logistics and transport booking
- Crop disease detection or yield prediction
- Real-time trading
- Coverage of every crop and every Indian market
- Native mobile applications, unless specifically required

## 10. Assumptions

- Historical price data can be obtained legally from a source such as Agmarknet, data.gov.in, eNAM-related public data, or a supplied dataset.
- Prices can be standardised, preferably to rupees per quintal.
- Enough history exists for the selected crop-market combinations.
- Users have access to a web browser and internet connection.
- Forecasts will be presented as estimates with uncertainty.

## 11. Limitations

- Historical patterns cannot fully predict policy decisions or extreme events.
- Sparse or poor-quality market data can reduce accuracy.
- A model trained for one crop or market may not transfer reliably to another.
- Forecast quality will vary by crop, market, season, and horizon.
- The system cannot account for an individual farmer's crop quality, exact transport cost, credit pressure, or storage condition unless those inputs are added.

## 12. Success criteria

The project will be considered successful when:

1. The agreed core user journey works end to end.
2. Forecasts are generated from a documented, reproducible data and modelling pipeline.
3. Model performance is measured honestly against baselines using time-aware evaluation.
4. Users can understand the forecast, units, trend, uncertainty, and limitations.
5. Major functional, API, validation, and edge-case tests pass.
6. The application is deployed, or any deployment limitation is documented.
7. GitHub and project documentation are professional and complete.
8. Pradeep can explain the problem, architecture, data flow, model choice, trade-offs, limitations, and scaling approach in an interview.

## 13. Missing information to clarify

1. Is this for college, a portfolio, a startup/product, or another purpose? What is the deadline?
2. Which state/region, crops, and markets should we prioritise, or should the MVP cover a broader area?
3. Do you already have a dataset? If yes, what source, years, crops, and fields does it contain?
4. What forecast period matters most: 7 days, 14 days, 30 days, or another horizon?
5. Should the output be only price prediction, or also sell/hold guidance and nearby-market comparison?
6. Who is the main user, and which language(s) should the interface support?
7. What are your current skills in Python, JavaScript, ML, databases, and web development?
8. Are any technologies mandated, and what operating system/computer will you use?
9. Is this solo or a team project?
10. Is there a deployment budget, or must deployment use free tiers?

## 14. Phase 1 conclusion

The strongest version of this project is not “predict every crop price in India.” It is a focused, trustworthy decision-support system for selected Indian crop-market combinations, with clean data, honest evaluation, understandable forecasts, and a professional application around the model.

**Next step:** Clarify the questions above, finalise the MVP scope, and then move to Phase 2 — research and solution planning. No coding yet.

---

## 15. Decisions confirmed by Pradeep (21 December 2026)

- **Purpose:** Placement-focused project; it must demonstrate full-stack development, ML, system design, deployment, and interview readiness.
- **Priority states:** Uttar Pradesh, Bihar, Haryana, and Punjab.
- **Dataset:** No dataset yet; a public, legally usable source must be selected and audited.
- **Forecast horizons:** Pradeep answered "yes" to the proposed horizons, interpreted as supporting **7-day, 14-day, and 30-day** forecasts, subject to model validation.
- **Decision support:** Include cautious sell/hold guidance and nearby-market comparison.
- **Primary users:** Farmers and traders.
- **Existing skills:** Python, JavaScript, machine learning, databases, HTML, and CSS. Exact proficiency and operating system are still to be confirmed.
- **Mandated technologies:** None.
- **Team:** Solo project.
- **Deployment budget:** Free tiers only.

### Proposed decisions still to confirm
- Interface language: English with a Hindi toggle for the MVP; Punjabi can be a later enhancement.
- Candidate crops for data-coverage audit: wheat, paddy, potato, onion, maize, and mustard. The final MVP will select four or five with the strongest, most consistent data across the priority states.
- Coverage means selected well-reporting markets in the four states, not every mandi in those states.
