# Data Freshness Options — Fresher Agmarknet Prices

**Investigated:** 21 December 2026
**Project context date:** 21 December 2026
**Current historical snapshot:** filtered selected-crop/state data ends **2026-04-20** (raw 2026 file has a small number of other-crop/state rows dated 2026-04-21)
**Selected states:** Uttar Pradesh, Bihar, Haryana, Punjab
**Final MVP crops:** potato, onion, wheat, mustard, paddy

## Executive conclusion

1. **Best historical training base remains the current Agmarknet snapshot** for all five crops, because it has consistent market-level history through 2026-04-20 for the selected states/crops.
2. **Best no-credential fresher training supplement found:** Adrian McMahon's Kaggle onion/tomato/potato dataset. It was downloaded and audited: actual data run **2023-01-01 to 2026-12-03**. It can extend **onion and potato** training/recent-history data to 2026-12-03 in all four selected states, but it does **not** help wheat, mustard, or paddy.
3. **Best live/current update source:** the official **data.gov.in Agmarknet API** with Pradeep's own free API key stored only in `.env`. This is the only route that is both official and sustainable for all crops/states.
4. **Best no-key live fallback for a demo:** India API (`api.dharun.dev`) mandi endpoint. It was tested without credentials on 2026-12-21 and returned current rows dated **2026-12-21**, with source/licence metadata. It is a third-party mirror, keeps only the last 30 days, and must be labelled as a fallback mirror, not the official feed.
5. **Do not rely on `kn1ghtofzero/indian-agriculture-open` for freshness.** Its 2026 parquet was downloaded and audited: selected states/final crops still end **2026-04-20**. It is not fresher than the current snapshot.
6. **CEDA is not a live solution for this MVP.** It requires a free key, is non-commercial with citation/logo conditions, and third-party integration notes say its historical data lags by a few months.

## Evidence summary

| Option | Actual max date found | Crops/states fit | Access | Licence/terms | Recommendation |
|---|---:|---|---|---|---|
| Current HF snapshot `vignan188/mandi-india-daily-prices-2001-2026` | Selected data **2026-04-20** | All 5 crops, 4 states | Already downloaded | GODL-India attribution | Keep as main historical training base |
| `kn1ghtofzero/indian-agriculture-open` `mandi_daily_2001_2026/parquet/2026.parquet` | Selected data **2026-04-20**; all rows max **2026-04-21** | All crops/states in principle | Public HF download, 7,274,838 bytes | GODL-India 1.0 for mandi subset | Do not switch; no freshness gain |
| Kaggle `adrianmcmahon/india-onion-tomato-potato-mandi-prices` | **2026-12-03** audited | Onion + potato only for MVP; all 4 states | Public Kaggle API download tested; zip 16,431,788 bytes | GODL-India attribution stated | Use to extend onion/potato to 2026-12-03 |
| Official data.gov.in current-price resource `9ef84268-d588-465a-a308-a864a43d0070` | Current daily feed; mirrors showed **2026-12-21** rows | All crops/states reported that day | Free API key required | GODL-India | Best live update source |
| Official data.gov.in variety-wise historical resource | Used by Kaggle dataset to **2026-12-03** for onion/tomato/potato | Potentially all crops/states | Free API key required | GODL-India | Best backfill route after key is available |
| India API `api.dharun.dev/v1/mandi` | Tested rows dated **2026-12-21** | All reported crops/states; last 30 days only | No key for mandi endpoint; free key raises limits | Data GODL-India; show attribution from `meta.source` | Best no-key demo fallback |
| Mandi Price API `mandi-api.onrender.com` | Tested UP onion **2026-12-21**, Punjab wheat latest returned **2026-12-18** | Only Maharashtra, UP, Punjab, MP, Karnataka; misses Bihar/Haryana | No key; 100 requests/15 min/IP reported | CC BY-NC-SA 4.0 reported | Not suitable as main fallback for 4-state MVP |
| Farmer.in open prices JSON | File updated **2026-12-21**, but commodity aggregates only | National commodity aggregates, not market-level series | No key | Attribution requested; datasets CC BY 4.0 stated | Sanity check only, not training/live market feed |
| CEDA Agri Market API | No current max date verified without key; integration notes say lag of a few months | Historical prices + arrivals | Free key required | Non-commercial; citation + CEDA logo/text credit | Optional research source, not live MVP feed |
| Agmarknet portal reports/export | Current reports available through portal UI | Prices + arrivals, market-level | Public UI; archive reports may require CAPTCHA/manual export | Official portal; avoid automated scraping/CAPTCHA bypass | Manual verification/export only |

## 1. Hugging Face and Kaggle dataset checks

### 1.1 `kn1ghtofzero/indian-agriculture-open` — not fresher

- Dataset: https://huggingface.co/datasets/kn1ghtofzero/indian-agriculture-open
- Repository last modified: **2026-12-11T13:15:53Z** in HF metadata.
- Mandi subset stated licence: **GODL-India 1.0**.
- Its `SOURCE.md` says the mandi files are a Kaggle mirror of Agmarknet via data.gov.in, retrieved **2026-11-08**.
- Downloaded only `mandi_daily_2001_2026/parquet/2026.parquet` to `data/raw/kn1ght_mandi_daily_2026.parquet` (gitignored).
  - Size: **7,274,838 bytes**
  - SHA-256: `f02fa42ce358a35669c9d5786c15c04aa3665dba3ae762448ee18d26bbceb35a`
  - Rows: **593,539**
  - Schema: `State, District, Market, Commodity, Variety, Grade, Arrival_Date, Min_Price, Max_Price, Modal_Price, Commodity_Code`
  - All-row date range: **2025-12-30 to 2026-04-21**
  - Selected states + final crops: **17,855 rows**, date range **2025-12-30 to 2026-04-20**
  - Rows after 2026-04-20 for selected states/final crops: **0**

Interpretation: the file is slightly larger than the current 2026 file mainly because it includes 2025-12-30/31 rows. It does **not** solve the April-to-December gap.

Other HF mirrors checked by metadata (`kalpesh202006/...`, `sainath017/...`, `Devapriyaraja/...`) have the same 2026 parquet size/hash as the current snapshot file (`6,551,916` bytes, SHA-256 beginning `3f768db13bf08374`), so they are copies of the same snapshot, not fresher data.

`judicialmind/MandiBench` is gated, CC BY-NC-SA 4.0, and its series history is stated to run to **2026-05-15**, but it is a benchmark with selected series and non-commercial/share-alike terms. It is not a clean replacement for the MVP training/live pipeline.

### 1.2 Kaggle onion/tomato/potato — genuinely fresher for onion and potato

- Dataset: https://www.kaggle.com/datasets/adrianmcmahon/india-onion-tomato-potato-mandi-prices
- Kaggle updated timestamp: **2026-12-09T04:31:10.3Z**
- Stated coverage: **2023-01-01 to 2026-12-03**, 2,661,044 reports, onion/tomato/potato.
- Source/licence stated by creator: Agmarknet *Variety-wise Daily Market Prices Data of Commodity* via data.gov.in, downloaded **2026-12-04**, GODL-India with attribution.
- Kaggle file metadata:
  - `mandi_prices_2023_2026.parquet`: **22,871,456 bytes**, 2,661,044 rows
  - Total dataset bytes reported by Kaggle API: **23,593,847**
- Downloaded the public Kaggle bundle to `data/raw/kaggle_onion_tomato_potato_2023_2026.zip` (gitignored).
  - Zip size: **16,431,788 bytes**
  - SHA-256: `b3c9aec161d3b4e363255009651cefbf8ec58c17d6c0e176864625a100b02d64`
- Audited parquet schema:
  - `arrival_date, state, state_raw, district, market, market_raw, commodity, variety, grade, min_price, max_price, modal_price, commodity_code, flag`
  - Actual date range: **2023-01-01 to 2026-12-03**
  - Commodity counts: Onion 916,497; Potato 885,225; Tomato 859,322.

Selected-state audit for MVP crops in this dataset:

| Crop | State | Rows 2023-01-01–2026-12-03 | Latest | Markets |
|---|---|---:|---:|---:|
| Onion | Bihar | 14,090 | 2026-12-03 | 88 |
| Onion | Haryana | 67,460 | 2026-12-03 | 89 |
| Onion | Punjab | 63,945 | 2026-12-03 | 109 |
| Onion | Uttar Pradesh | 175,096 | 2026-12-03 | 251 |
| Potato | Bihar | 14,832 | 2026-12-03 | 85 |
| Potato | Haryana | 73,350 | 2026-12-03 | 91 |
| Potato | Punjab | 69,320 | 2026-12-03 | 115 |
| Potato | Uttar Pradesh | 205,025 | 2026-12-03 | 259 |

Rows after the current snapshot cutoff (**2026-04-20**) for onion/potato in the four states: **86,027**, latest **2026-12-03**. Rows after **2026-11-01**: **11,724**. Rows after **2026-12-01**: **716**.

Caveats before merging:

- Use only rows after 2026-04-20 to extend the existing snapshot, or deduplicate carefully on state/district/market/commodity/variety/grade/date/prices.
- The Kaggle file already canonicalises some market/state renames and keeps `market_raw`/`state_raw`; map its `market` values to the project's `market_canonical` rules and validate selected-market continuity.
- Respect the `flag` column for odd rows; do not silently train on flagged outliers.
- This improves onion/potato recency, but wheat/mustard/paddy still end 2026-04-20 until official API backfill or another lawful fresher source is obtained.
- Because crop freshness would differ, the UI/model metadata must show **per-crop data-as-of dates**, not one misleading global “live” date.

## 2. Official data.gov.in route — recommended live/backfill source

There are two relevant official resources:

1. **Current daily prices**
   - Resource: `9ef84268-d588-465a-a308-a864a43d0070`
   - Title: *Current Daily Price of Various Commodities from Various Markets (Mandi)*
   - URL: https://www.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070
   - Fields reported by mirrors/docs: `state, district, market, commodity, variety, grade, arrival_date, min_price, max_price, modal_price`
   - Use for daily current-price ingestion once Pradeep has a key.

2. **Variety-wise historical prices**
   - Resource page: https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity
   - This is the source the Kaggle onion/tomato/potato creator says was pulled in date windows and downloaded on 2026-12-04, reaching 2026-12-03 for those crops.
   - Use for backfilling **2026-04-21 onward** for wheat, mustard, paddy, and also onion/potato if we want one official pipeline for all crops.

Important commodity-name note from live mirror testing: current feed uses **`Paddy(Common)`**, while the historical snapshot includes `Paddy (Dhan)(Common)` and `Paddy (Common)`. The ingestion mapping must include all three and must not accidentally include basmati/fine/grade-A paddy unless the product scope changes.

### What Pradeep must do

1. Go to https://data.gov.in/ and register/sign in with his own account.
2. Open **My Account** / profile/developer area and generate/copy the API key.
3. Put it only in the local `.env` file, for example:
   - `DATA_GOV_IN_API_KEY=<paste key locally>`
4. Do **not** paste the key in chat, GitHub, screenshots, frontend code, or committed files.
5. Tell the team only that the key is ready; then ingestion can be run locally/deployed with the key as a server-side environment variable.
6. For deployment, add the same variable in the backend host's secret/environment settings. Never expose it to the React frontend.

Suggested ingestion design once the key exists:

- Backfill by crop/state/date windows from 2026-04-21 to the latest available date, paging until the API total is exhausted.
- Store raw responses or raw rows with retrieval timestamp, resource ID, and query filters for auditability.
- Validate row counts per window against API totals where available.
- Canonicalise market names, commodity names, dates, and units before merging.
- Run a daily scheduled pull for current prices; keep the last successful snapshot and show its date if the official API is down.
- Display attribution: “Mandi prices from Agmarknet, Directorate of Marketing and Inspection, Ministry of Agriculture and Farmers Welfare, Government of India, via data.gov.in (GODL-India).”

## 3. Public current-price APIs/mirrors tested

### 3.1 India API (`api.dharun.dev`) — best no-key fallback

- Docs: https://api.dharun.dev/docs/mandi
- Endpoint tested: `GET https://api.dharun.dev/v1/mandi`
- Docs state: Agmarknet/data.gov.in prices, checked every three hours, **last 30 days kept**; `date` must be within the last 30 days; `limit` 1–1000.
- No API key was used in testing. The service generally allows most endpoints without a key; a free key raises limits. Documented keyless limit: 600 units/minute per client.
- Response includes `meta.source` with dataset name, data.gov.in URL, GODL-India licence, retrieval timestamp, and attribution text.
- Tested retrieval metadata: source retrieved **2026-12-21T17:11:54Z**.

Row-count test (`meta.total`, limit=1) for selected states/crops:

| Date | Potato | Onion | Wheat | Mustard | Paddy(Common) |
|---|---:|---:|---:|---:|---:|
| Latest = 2026-12-21 | 132 | 106 | 23 | 5 | 50 |
| 2026-12-20 | 44 | 31 | 14 | 1 | 39 |
| 2026-12-18 | 141 | 112 | 20 | 6 | 48 |
| 2026-12-15 | 221 | 147 | 195 | 22 | 286 |
| 2026-12-03 | 199 | 119 | 198 | 30 | 336 |

Example latest-day state counts:

- Potato: UP 17, Bihar 16, Haryana 53, Punjab 46
- Onion: UP 8, Bihar 14, Haryana 41, Punjab 43
- Wheat: UP 22, Bihar 0, Haryana 1, Punjab 0
- Mustard: UP 2, Bihar 0, Haryana 3, Punjab 0
- Paddy(Common): UP 48, Bihar 1, Haryana 1, Punjab 0

Interpretation: it is genuinely current, but daily reporting is sparse for some crop/state combinations, especially wheat/mustard/paddy outside UP on 2026-12-21. That is a reporting-coverage issue, not proof the mirror is stale. For forecasts, the app should use the latest available observation per selected market and show its exact date; it should not pretend every market reported today.

Reliability/terms assessment:

- Strengths: documented, JSON, source/licence metadata in every response, attribution text provided, last-30-days date parameter, no key needed for demo.
- Risks: third-party service, no SLA, could change limits/endpoints, only 30 days retained, and it cannot backfill April–November 2026.
- Use only as a labelled fallback or temporary demo feed. Cache daily results server-side; do not call it on every page view.

### 3.2 Mandi Price API (`mandi-api.onrender.com`) — partial-state fallback only

- Docs/marketing pages describe a free keyless API, re-synced daily, 100 requests/15 minutes/IP, CC BY-NC-SA 4.0.
- Tested `GET /v1/states`: returned Maharashtra, Uttar Pradesh, Punjab, Madhya Pradesh, Karnataka.
- Tested UP onion: returned rows dated **2026-12-21**.
- Tested Punjab wheat: latest returned row in the sample was **2026-12-18**.
- Bihar and Haryana requests returned HTTP 404 `INVALID_STATE`.

Interpretation: useful for UP/Punjab experiments, but it fails the four-state MVP requirement and has non-commercial/share-alike terms. Do not make it the main live source.

### 3.3 Farmer.in open prices JSON — aggregate sanity check only

- Page: https://farmer.in/for-agents/
- Endpoint tested: `https://farmer.in/api/open/prices.json`
- Response updated date: **2026-12-21**.
- Structure: commodity-level aggregates with price/min/max/unit/MSP/major states/markets count, not market-level daily series.
- The page requests attribution to Farmer.in with canonical link, as-of date, and verify-locally caveat; open datasets are described as CC BY 4.0.

Interpretation: could be used for a national sanity check, but it cannot train market-level models or populate selected-market history.

### 3.4 Other mirrors seen

Several websites showed current Agmarknet-derived prices dated 2026-12-20 or 2026-12-21, which confirms the official feed is current. However, most are presentation websites, not documented APIs with clear reuse terms. Do not scrape them for the product. Prefer the official API, or the documented India API fallback with attribution.

## 4. CEDA access requirements

- CEDA data portal: https://ceda.ifre.org.in/data-portal/
- CEDA API terms: https://ceda.ifre.org.in/api-terms-conditions/
- CEDA API documentation: https://api.ceda.ashoka.edu.in/documentation/
- CEDA describes Agri Market Data as Ministry of Agriculture and Farmers Welfare daily commodity prices and arrivals from regulated mandis since 2001, with monthly aggregated price/quantity trends in the portal description.
- Terms state users may download/display/include data in other products for **non-commercial purposes** at no cost, subject to citation and crediting Centre for Economic Data & Analysis, Ashoka University, including CEDA logo placement in visualisations/applications.
- The terms page citation still says “CEDA Agri Market Data (CEDA-AMD), 2000-2023”, which is stale relative to the project date and should be clarified before relying on it.
- A third-party Agmarknet MCP integration describes CEDA as requiring a free `CEDA_API_KEY`, historical 2000–present, but lagging by a few months. That lag was not independently verified without a key.

Recommendation: CEDA may be valuable later for arrivals and cleaned historical research, especially because arrivals are missing from the current snapshot. It is not the fastest route to December 2026 live prices, and its non-commercial/logo conditions make it less clean than GODL-India official data for a placement demo that may later become a product.

## 5. Agmarknet portal export/API routes

- Portal: https://agmarknet.gov.in/
- The portal provides price and arrival reports by state/district/market/commodity/date and is the official human-facing source.
- Public guides describe Excel/CSV export for report results, but export is query-result oriented and not a stable bulk historical API.
- One third-party marketplace note claims Agmarknet archive reports are CAPTCHA-gated and that an upstream API date parameter is ignored. That claim was not independently verified here, and CAPTCHA bypass/scraping should not be attempted.
- An unofficial PyPI SDK (`agmarknet`) claims to wrap an official Agmarknet REST API with price/arrival reports and historical chunking. Because it is unofficial and the underlying endpoint/terms were not verified in this investigation, do not depend on it for the MVP without a separate legal/technical review.

Recommendation: use the portal for manual spot-checks and screenshots/verification. Use data.gov.in API for programmatic ingestion.

## 6. Recommended data strategy

### Historical training

1. Keep current snapshot as the all-crop base through **2026-04-20**.
2. Merge Kaggle onion/potato rows after **2026-04-20** through **2026-12-03**, with deduplication, flag handling, and market canonicalisation.
3. Once Pradeep's data.gov.in key is available, backfill all five crops from **2026-04-21** to latest through the official variety-wise resource; then replace the Kaggle supplement with the official pull or keep it only as a cross-check.
4. Record per-crop/per-market `data_as_of` dates in model metadata and API responses.

### Live/current prices

1. Primary: official data.gov.in current-price resource, pulled server-side daily with Pradeep's key.
2. Fallback if key/API unavailable: India API mandi endpoint, cached daily, with visible attribution and “third-party mirror” labelling.
3. If neither is available: show the latest stored observation date prominently and disable “today/live” language.

### Demo labelling rules

- If using only the April snapshot: label as **“Historical demo data through 20 Apr 2026 — not live prices.”**
- If onion/potato are extended but wheat/mustard/paddy are not: label per crop, e.g. **“Onion/Potato data through 3 Dec 2026; Wheat/Mustard/Paddy through 20 Apr 2026.”**
- If using India API fallback: label as **“Current prices via India API mirror of Agmarknet/data.gov.in; latest market report shown with its date. Official feed pending.”**
- If using official API: label as **“Agmarknet via data.gov.in; last updated <timestamp>; individual mandis report on different days.”**
- Never call a forecast “live” if its input price is months old. Show forecast origin date and input data-as-of date next to every forecast.
- Sell/hold guidance must include the price date and a verify-locally disclaimer.

## 7. Files added during this investigation

Both files are under gitignored `data/raw/` and should not be committed:

- `data/raw/kn1ght_mandi_daily_2026.parquet` — audited, no freshness gain.
- `data/raw/kaggle_onion_tomato_potato_2023_2026.zip` — audited, extends onion/potato to 2026-12-03.

No credentials were used, no deployment/push was performed, and no CAPTCHA or terms-violating scraping was attempted.
