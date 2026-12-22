# Day-1 Data Audit — Agmarknet Mandi Prices

**Audit date:** 21 December 2026
**Scope:** Uttar Pradesh, Bihar, Haryana, Punjab; candidate crops wheat, paddy, potato, onion, maize, mustard
**Filtered rows:** 1,405,740
**Filtered date range:** 2021-01-01 to 2026-04-20
**Latest filtered record:** 2026-04-20

## Source and licence

- Historical files were taken from the Hugging Face dataset `vignan188/mandi-india-daily-prices-2001-2026`, yearly parquet files at `data/mandi_daily_by_year/mandi_daily_YYYY.parquet`.
- The dataset is sourced from Agmarknet / data.gov.in (Directorate of Marketing and Inspection, Government of India) and is used under the Government Open Data License – India (GODL-India). Attribution: **Agmarknet, Directorate of Marketing and Inspection, Ministry of Agriculture and Farmers Welfare, Government of India, via data.gov.in.**
- Only 2021–2026 files were downloaded, into `data/raw/` (gitignored; raw data is not committed). A free data.gov.in API key is still recommended for live official updates after this historical snapshot.
- **Freshness warning:** the newest record in this snapshot is 2026-04-20, so it is a historical training snapshot, not a live feed as of December 2026.

## Raw files downloaded

| file | size_mb | rows | date_min | date_max | distinct_dates | sha256_first16 |
| --- | --- | --- | --- | --- | --- | --- |
| mandi_daily_2021.parquet | 42.2 | 3,827,438 | 2021-01-01 | 2021-12-31 | 365 | 5eae40f34178db17 |
| mandi_daily_2022.parquet | 49.8 | 4,476,887 | 2022-01-01 | 2022-12-31 | 365 | 5b20a545407c9196 |
| mandi_daily_2023.parquet | 49.3 | 4,415,064 | 2023-01-01 | 2023-12-31 | 365 | 0b76d03b08f2d3b2 |
| mandi_daily_2024.parquet | 69 | 5,527,169 | 2024-01-01 | 2024-12-31 | 366 | 74430fe70839da14 |
| mandi_daily_2025.parquet | 71.9 | 5,827,604 | 2025-01-01 | 2025-12-31 | 343 | 65a848dfc4be3f84 |
| mandi_daily_2026.parquet | 6.6 | 582,310 | 2026-01-01 | 2026-04-21 | 106 | 3f768db13bf08374 |

## Schema

```text
State: string not null
District: string not null
Market: string not null
Commodity: string not null
Variety: string not null
Grade: string not null
Arrival_Date: date32[day] not null
Min_Price: double
Max_Price: double
Modal_Price: double
Commodity_Code: int64
```

Prices are modal/min/max prices as reported by mandis (Agmarknet reports these in ₹/quintal). There is no arrivals quantity, weather, or market coordinates column in these files; weather must be joined separately (Open-Meteo) by district/market location and date.

## Commodity mapping

| Canonical crop | Source Commodity values included |
|---|---|
| Wheat | `Wheat` |
| Paddy | `Paddy (Dhan)(Common)`, `Paddy (Common)` |
| Potato | `Potato` |
| Onion | `Onion` |
| Maize | `Maize` |
| Mustard | `Mustard` |

Deliberately excluded: `Wheat Atta` and `Mustard Oil` (processed products), `Rice` (milled), `Paddy (Dhan)(Basmati)` / `Paddy (Basmati)` (premium segment with different price behaviour), `Sweet Potato`, `Onion Green`, and `Indian Colza (Sarson)` (small and ambiguous for this MVP). All varieties and grades of the included commodities are retained in the processed file; modelling should aggregate to one modal price per crop-market-day (median across varieties/grades) or model the dominant variety, and document the choice.

State names matched exactly: `Uttar Pradesh`, `Bihar`, `Haryana`, `Punjab` (Uttarakhand is a separate state value and was excluded).

## Rows by year and crop (filtered)

| year | Maize | Mustard | Onion | Paddy | Potato | Wheat |
| --- | --- | --- | --- | --- | --- | --- |
| 2,021 | 11,092 | 28,338 | 73,455 | 14,316 | 79,768 | 43,648 |
| 2,022 | 13,829 | 33,501 | 93,624 | 16,979 | 101,197 | 48,233 |
| 2,023 | 15,342 | 27,523 | 87,510 | 19,809 | 95,314 | 45,493 |
| 2,024 | 14,392 | 17,916 | 88,928 | 21,424 | 95,536 | 46,851 |
| 2,025 | 13,395 | 16,375 | 79,351 | 16,806 | 84,724 | 43,241 |
| 2,026 | 387 | 1,085 | 4,209 | 1,800 | 5,455 | 4,894 |

## Coverage by crop

| crop | rows | reporting_days | markets | districts | date_min | latest | median_modal |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Potato | 461,994 | 1,905 | 529 | 157 | 2021-01-01 | 2026-04-20 | 1,020 |
| Onion | 427,077 | 1,902 | 520 | 156 | 2021-01-01 | 2026-04-20 | 1,700 |
| Wheat | 232,360 | 1,898 | 563 | 131 | 2021-01-01 | 2026-04-20 | 2,310 |
| Mustard | 124,738 | 1,896 | 292 | 104 | 2021-01-01 | 2026-04-20 | 6,000 |
| Paddy | 91,134 | 1,895 | 434 | 116 | 2021-01-01 | 2026-04-20 | 2,110 |
| Maize | 68,437 | 1,879 | 204 | 87 | 2021-01-01 | 2026-04-19 | 2,100 |

## Coverage by crop and state

| crop | State | rows | reporting_days | markets | districts | date_min | latest | median_modal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Maize | Bihar | 218 | 183 | 12 | 11 | 2022-01-06 | 2023-04-22 | 2,037.5 |
| Maize | Haryana | 1,669 | 594 | 23 | 10 | 2021-03-10 | 2025-10-17 | 1,900 |
| Maize | Punjab | 2,104 | 590 | 50 | 15 | 2021-05-10 | 2026-03-15 | 1,970 |
| Maize | Uttar Pradesh | 64,446 | 1,879 | 119 | 51 | 2021-01-01 | 2026-04-19 | 2,100 |
| Mustard | Bihar | 300 | 202 | 7 | 5 | 2022-01-06 | 2023-05-21 | 7,000 |
| Mustard | Haryana | 8,814 | 1,378 | 78 | 20 | 2021-02-19 | 2026-04-20 | 5,675 |
| Mustard | Punjab | 282 | 244 | 6 | 6 | 2022-04-04 | 2026-04-13 | 5,500 |
| Mustard | Uttar Pradesh | 115,342 | 1,893 | 204 | 73 | 2021-01-01 | 2026-04-20 | 6,050 |
| Onion | Bihar | 23,421 | 1,405 | 91 | 38 | 2021-11-16 | 2026-03-31 | 1,900 |
| Onion | Haryana | 68,912 | 1,900 | 88 | 21 | 2021-01-01 | 2026-04-20 | 1,700 |
| Onion | Punjab | 78,703 | 1,900 | 111 | 23 | 2021-01-01 | 2026-04-20 | 1,900 |
| Onion | Uttar Pradesh | 256,041 | 1,902 | 235 | 74 | 2021-01-01 | 2026-04-20 | 1,640 |
| Paddy | Bihar | 347 | 217 | 9 | 7 | 2022-02-03 | 2026-03-30 | 2,325 |
| Paddy | Haryana | 4,894 | 720 | 76 | 18 | 2021-10-03 | 2026-03-17 | 2,369 |
| Paddy | Punjab | 11,894 | 352 | 160 | 21 | 2021-01-02 | 2025-11-05 | 2,203 |
| Paddy | Uttar Pradesh | 73,999 | 1,893 | 194 | 70 | 2021-01-01 | 2026-04-20 | 2,050 |
| Potato | Bihar | 23,926 | 1,428 | 91 | 39 | 2021-11-16 | 2026-04-01 | 1,400 |
| Potato | Haryana | 74,539 | 1,904 | 89 | 21 | 2021-01-01 | 2026-04-20 | 1,000 |
| Potato | Punjab | 87,484 | 1,904 | 119 | 23 | 2021-01-01 | 2026-04-20 | 900 |
| Potato | Uttar Pradesh | 276,045 | 1,904 | 235 | 74 | 2021-01-01 | 2026-04-20 | 1,050 |
| Wheat | Bihar | 2,207 | 1,051 | 17 | 13 | 2022-01-03 | 2026-02-28 | 2,375 |
| Wheat | Haryana | 5,443 | 462 | 105 | 21 | 2021-03-22 | 2026-04-20 | 2,275 |
| Wheat | Punjab | 10,289 | 421 | 183 | 23 | 2021-04-10 | 2026-04-20 | 2,125 |
| Wheat | Uttar Pradesh | 214,421 | 1,897 | 263 | 74 | 2021-01-01 | 2026-04-20 | 2,320 |

Reading this table: Uttar Pradesh dominates every crop. Bihar is usable mainly for potato and onion; Bihar maize and mustard stop in April/May 2023, and Bihar paddy is very sparse. Punjab mustard and maize are sparse, and wheat/paddy in Haryana and Punjab are strongly seasonal (many markets, few reporting days each). The product must show “insufficient data” for weak crop-state combinations instead of fabricating a forecast.

## Modal-price quality

| crop | rows | modal_missing | modal_le_zero | modal_outside_min_max_pct | exact_duplicates | median_modal | p01_modal | p99_modal | min_modal | max_modal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Potato | 461,994 | 0 | 0 | 0 | 0 | 1,020 | 400 | 2,500 | 3 | 20,000 |
| Onion | 427,077 | 0 | 0 | 0 | 0 | 1,700 | 800 | 4,500 | 10.5 | 460,000 |
| Wheat | 232,360 | 0 | 0 | 0 | 0 | 2,310 | 1,610 | 2,940 | 188 | 24,000 |
| Mustard | 124,738 | 0 | 0 | 0 | 0 | 6,000 | 4,600 | 7,600 | 545 | 17,800 |
| Paddy | 91,134 | 0 | 0 | 0 | 0 | 2,110 | 1,440 | 3,500 | 186.8 | 6,300 |
| Maize | 68,437 | 0 | 0 | 0 | 0 | 2,100 | 1,255 | 2,556.28 | 321 | 7,020 |

- No missing, zero, or negative modal prices, and no modal price outside its min–max range, in the filtered data. There are no exact duplicate rows.
- Extreme values still exist (for example onion max ₹460,000/quintal and potato min ₹3/quintal), so outlier handling is mandatory before training: crop-market rolling-median/MAD checks and winsorising or filtering with a documented rule. Do not delete genuine price spikes blindly.
- 1,377,837 crop-market-days are present; 27,355 (1.99%) have more than one row because of multiple varieties/grades, so aggregation to crop-market-day is required.

## November 2025 naming/coverage discontinuity

Market names gain an `APMC` suffix from December 2025 and reporting volume drops sharply after 5 November 2025. The processed file therefore adds `market_canonical` (trailing ` APMC` removed) so pre/post series can be joined, but renamed markets that changed more than the suffix will still need manual mapping.

| month | rows | markets | apmc_suffix_rows |
| --- | --- | --- | --- |
| 2025-10 | 18,147 | 494 | 0 |
| 2025-11 | 1,579 | 416 | 15 |
| 2025-12 | 5,394 | 355 | 5,394 |
| 2026-01 | 5,157 | 353 | 5,157 |
| 2026-02 | 2,971 | 356 | 2,971 |
| 2026-03 | 2,195 | 274 | 2,195 |
| 2026-04 | 7,507 | 495 | 7,507 |

## Recommended final crops

**Potato, Onion, Wheat, Mustard, and Paddy.** Potato and onion have the strongest four-state coverage; wheat is the key regional staple; mustard and paddy add oilseed/staple diversity with strong Uttar Pradesh and Haryana/Punjab seasonal data. **Maize is dropped from the MVP** because coverage outside Uttar Pradesh is weak and Bihar maize ends in April 2023; it can return as a stretch crop.

## Selected MVP markets

Selection rule: for each final crop-state, rank canonical markets by reporting days from 2023-01-01 to 2025-11-05, require at least 50 such days, prefer markets with at least five reporting days from December 2025 onward when at least three qualify (otherwise any post-transition reporting, with a seasonal exception where none do, e.g. Punjab paddy), and take up to three. One duplicate-like Sheikhpura (Bihar) series per crop was excluded. Crop-state combinations with no qualifying market must be shown as unavailable in the MVP.

| crop | State | District | market_canonical | days_2023_to_2025_11_05 | days_post_2025_12 | latest | median_modal_pre |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Potato | Uttar Pradesh | Pillibhit | Pilibhit | 1,011 | 13 | 2026-01-07 | 1,099.5 |
| Potato | Uttar Pradesh | Sambhal | Sambhal | 1,008 | 54 | 2026-04-20 | 850 |
| Potato | Uttar Pradesh | Balrampur | Tulsipur | 1,002 | 42 | 2026-04-18 | 1,150 |
| Potato | Bihar | Sheohar | Sheohar | 793 | 22 | 2026-04-01 | 1,900 |
| Potato | Bihar | Bhojpur | Aarah | 708 | 39 | 2026-03-29 | 1,900 |
| Potato | Bihar | Rohtas | Natwar | 585 | 33 | 2026-03-29 | 1,300 |
| Potato | Haryana | Panchkula | Barwala | 970 | 35 | 2026-04-17 | 800 |
| Potato | Haryana | Mahendragarh-Narnaul | Narnaul | 954 | 35 | 2026-04-18 | 1,200 |
| Potato | Haryana | Sonipat | Ganaur | 919 | 32 | 2026-04-08 | 1,400 |
| Potato | Punjab | Bhatinda | Bhagta Bhai Ka | 952 | 34 | 2026-04-13 | 1,000 |
| Potato | Punjab | Tarntaran | Patti | 920 | 12 | 2026-04-18 | 900 |
| Potato | Punjab | Mohali | Dera Bassi | 874 | 25 | 2026-04-13 | 1,200 |
| Onion | Uttar Pradesh | Sambhal | Sambhal | 1,021 | 46 | 2026-04-17 | 1,500 |
| Onion | Uttar Pradesh | Pillibhit | Pilibhit | 1,017 | 13 | 2026-02-21 | 1,498 |
| Onion | Uttar Pradesh | Bulandshahar | Gulavati | 1,015 | 42 | 2026-04-18 | 2,000 |
| Onion | Bihar | Sheohar | Sheohar | 797 | 17 | 2026-03-24 | 2,700 |
| Onion | Bihar | Samastipur | Tajpur | 690 | 19 | 2026-03-31 | 2,600 |
| Onion | Bihar | Banka | Barahat | 640 | 44 | 2026-03-31 | 3,200 |
| Onion | Haryana | Panchkula | Barwala | 972 | 41 | 2026-04-17 | 1,700 |
| Onion | Haryana | Hissar | Hansi | 950 | 34 | 2026-04-15 | 2,000 |
| Onion | Haryana | Mahendragarh-Narnaul | Narnaul | 949 | 46 | 2026-04-18 | 1,550 |
| Onion | Punjab | Bhatinda | Bhagta Bhai Ka | 967 | 26 | 2026-04-19 | 2,100 |
| Onion | Punjab | Tarntaran | Patti | 959 | 12 | 2026-01-28 | 1,800 |
| Onion | Punjab | Mohali | Dera Bassi | 862 | 35 | 2026-04-17 | 2,400 |
| Wheat | Uttar Pradesh | Raebarelli | Raibareilly | 980 | 27 | 2026-04-18 | 2,425 |
| Wheat | Uttar Pradesh | Pratapgarh | Pratapgarh | 954 | 51 | 2026-04-20 | 2,480 |
| Wheat | Uttar Pradesh | Raebarelli | Lalganj | 948 | 47 | 2026-04-19 | 2,450 |
| Wheat | Bihar | Muzaffarpur | Muzaffarpur | 453 | 10 | 2026-02-28 | 2,550 |
| Wheat | Haryana | Sonipat | New Grain Market , Sonipat | 151 | 5 | 2026-04-20 | 2,275 |
| Wheat | Haryana | Mahendragarh-Narnaul | Khanina | 116 | 8 | 2026-04-14 | 2,425 |
| Wheat | Haryana | Sirsa | New Grain Market , Sirsa | 91 | 7 | 2026-04-17 | 2,275 |
| Wheat | Punjab | Fazilka | Abohar | 142 | 5 | 2026-04-20 | 2,275 |
| Wheat | Punjab | Nawanshahr | Nawanshahar | 108 | 6 | 2026-04-19 | 2,429.5 |
| Wheat | Punjab | Sangrur | Amargarh | 103 | 1 | 2026-04-14 | 2,275 |
| Mustard | Uttar Pradesh | Kanpur Dehat | Pukharayan | 868 | 39 | 2026-04-18 | 5,700 |
| Mustard | Uttar Pradesh | Jaunpur | Mugrabaadshahpur | 861 | 16 | 2026-01-15 | 5,665 |
| Mustard | Uttar Pradesh | Auraiya | Auraiya | 859 | 24 | 2026-04-13 | 5,450 |
| Mustard | Haryana | Hissar | Adampur | 511 | 7 | 2026-04-08 | 5,400 |
| Mustard | Haryana | Hissar | Hissar | 408 | 24 | 2026-04-20 | 5,500 |
| Mustard | Haryana | Sirsa | Ellanabad | 406 | 9 | 2026-04-18 | 5,177.5 |
| Mustard | Punjab | Fazilka | Abohar | 178 | 4 | 2026-04-13 | 5,570 |
| Paddy | Uttar Pradesh | Raebarelli | Raibareilly | 956 | 30 | 2026-04-19 | 2,300 |
| Paddy | Uttar Pradesh | Raebarelli | Lalganj | 919 | 49 | 2026-04-18 | 2,300 |
| Paddy | Uttar Pradesh | Balrampur | Tulsipur | 888 | 38 | 2026-04-19 | 2,050 |
| Paddy | Bihar | Sheikhpura | Shekhpura | 75 | 39 | 2026-03-30 | 2,325 |
| Paddy | Haryana | Hissar | Hansi | 300 | 20 | 2026-03-17 | 3,500 |
| Paddy | Haryana | Sirsa | New Grain Market , Sirsa | 259 | 16 | 2026-02-17 | 3,180 |
| Paddy | Haryana | Sirsa | Ellanabad | 156 | 7 | 2026-01-08 | 3,200 |
| Paddy | Punjab | Mansa | Bhikhi | 129 | 0 | 2025-11-05 | 2,320 |
| Paddy | Punjab | Fazilka | Jalalabad | 122 | 0 | 2025-10-24 | 2,320 |
| Paddy | Punjab | Mohali | Kharar | 122 | 0 | 2025-11-03 | 2,320 |

## Outputs

- `data/processed/mandi_prices_4states_candidate_crops_2021_2026.parquet` — filtered rows with snake_case columns plus `crop` and `market_canonical` (gitignored).
- `data/processed/crop_state_summary.csv`, `data/processed/market_consistency.csv`, `data/processed/selected_markets.csv` — audit summaries (gitignored).
- Reproduce with `.venv/bin/python ml/src/data_audit.py` after downloading the raw yearly files into `data/raw/`.

## Limitations and next steps

1. Snapshot ends 2026-04-20; connect the official data.gov.in/Agmarknet API for current prices before claiming live forecasts.
2. No arrivals, weather, MSP, or coordinates in this dataset; join Open-Meteo weather by geocoded district/market and add MSP/seasonal benchmarks separately.
3. Bihar coverage is thin outside potato/onion; do not promise equal quality across all four states.
4. Market renaming after November 2025 needs a maintained canonical-market mapping table.
5. Outliers and variety/grade multiplicity must be handled in the modelling pipeline with leakage-safe, chronological validation.
