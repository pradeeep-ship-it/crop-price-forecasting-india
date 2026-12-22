// API client aligned to the FastAPI backend contract (backend/app/schemas/api.py
// and backend/app/api/*.py). Live IDs are integers from the database; demo IDs
// are strings and are only used in clearly-labelled demo mode.

const BASE = (import.meta.env?.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '')

export const apiBaseUrl = BASE

async function request(path, options = {}) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), options.timeout ?? 6000)
  try {
    const res = await fetch(`${BASE}${path}`, {
      headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
      ...options,
      signal: controller.signal,
    })
    if (!res.ok) {
      // Backend errors: { detail: { code, message } }. Surface both so the UI
      // can be honest about e.g. forecast_not_available (501).
      let code = null
      let message = `API ${res.status} for ${path}`
      try {
        const body = await res.json()
        const detail = body?.detail
        if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
          code = detail.code ?? null
          message = detail.message ?? message
        } else if (typeof detail === 'string') {
          message = detail
        }
      } catch { /* keep default message */ }
      const error = new Error(message)
      error.status = res.status
      error.code = code
      throw error
    }
    return await res.json()
  } finally {
    clearTimeout(timer)
  }
}

export const buildQuery = (params) => {
  const p = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') p.set(k, v)
  })
  const s = p.toString()
  return s ? `?${s}` : ''
}

/** Accept arrays, or the backend's named-list envelopes ({prices:[...]}, …). */
export function asList(payload, keys = ['items', 'data', 'results', 'points', 'prices', 'forecasts', 'markets']) {
  if (Array.isArray(payload)) return payload
  if (!payload || typeof payload !== 'object') return []
  for (const k of keys) if (Array.isArray(payload[k])) return payload[k]
  return []
}

export const num = (...vals) => {
  for (const v of vals) {
    const n = Number(v)
    if (v !== null && v !== undefined && v !== '' && Number.isFinite(n)) return n
  }
  return null
}

/** StateOut / CropOut / MarketOut -> select option, preserving live int IDs. */
export function normaliseOption(item) {
  if (typeof item === 'string') return { id: item, name: item }
  const name = item.name ?? item.label ?? item.market_name ?? String(item.id ?? '')
  return { ...item, id: item.id ?? name, name, nameHi: item.name_hi ?? null }
}

/** PriceHistoryResponse {prices:[{price_date, modal_price, …}]} */
export function normaliseHistory(payload) {
  return asList(payload, ['prices'])
    .map((r) => ({
      date: String(r.price_date ?? r.date ?? r.arrival_date ?? '').slice(0, 10),
      price: num(r.modal_price, r.price),
      minPrice: num(r.min_price),
      maxPrice: num(r.max_price),
      arrivalsQuintals: num(r.arrivals_quintals),
    }))
    .filter((r) => r.date && r.price !== null)
    .sort((a, b) => a.date.localeCompare(b.date))
}

/** ForecastResponse {forecasts:[{target_date, predicted_price, lower_price, upper_price, model_version, generated_at}]} */
export function normaliseForecast(payload) {
  const points = asList(payload, ['forecasts'])
    .map((r) => ({
      date: String(r.target_date ?? r.date ?? '').slice(0, 10),
      price: num(r.predicted_price, r.price),
      lower: num(r.lower_price, r.lower),
      upper: num(r.upper_price, r.upper),
      horizonDays: num(r.horizon_days),
      modelVersion: r.model_version ?? null,
      generatedAt: r.generated_at ?? null,
    }))
    .filter((r) => r.date && r.price !== null)
    .sort((a, b) => a.date.localeCompare(b.date))
  const last = points.at(-1)
  return {
    points,
    meta: {
      horizonDays: num(payload?.horizon_days, last?.horizonDays),
      modelVersion: last?.modelVersion ?? payload?.model_version ?? null,
      generatedAt: last?.generatedAt ?? payload?.generated_at ?? null,
      // Honest freshness: origin/latest observed price date, not generated_at.
      dataAsOf: payload?.data_as_of ?? payload?.origin_date ?? null,
      freshnessNote: payload?.freshness_note ?? null,
      unit: payload?.unit ?? null,
    },
  }
}

/** MarketCompareResponse {markets:[{market_id, market_name, latest_modal_price,
 *  latest_price_date, distance_km_from_reference,
 *  estimated_transport_cost_per_quintal, estimated_net_price_per_quintal,
 *  estimated_net_total, trend_percent_30d, volatility_cv_90d,
 *  net_mandi_score, price_basis, score_components, rank}], note, ...}
 *  Net price exists only when the user supplied transport inputs. */
export function normaliseComparison(payload) {
  const rows = asList(payload, ['markets']).map((r, i) => ({
    id: r.market_id ?? r.id ?? i,
    name: r.market_name ?? r.name ?? `Market ${i + 1}`,
    price: num(r.latest_modal_price, r.modal_price, r.price),
    priceDate: r.latest_price_date ? String(r.latest_price_date).slice(0, 10) : null,
    distanceKm: num(r.distance_km_from_reference, r.distance_km),
    transportPerQuintal: num(r.estimated_transport_cost_per_quintal),
    netPrice: num(r.estimated_net_price_per_quintal, r.net_price),
    netTotal: num(r.estimated_net_total),
    transportTotal: num(r.estimated_transport_total),
    trendPercent30d: num(r.trend_percent_30d),
    volatilityCv90d: num(r.volatility_cv_90d),
    observations90d: num(r.observations_90d),
    score: num(r.net_mandi_score, r.score),
    priceBasis: r.price_basis ?? (num(r.estimated_net_price_per_quintal) !== null ? 'net' : 'headline'),
    rank: num(r.rank),
    scoreComponents: (Array.isArray(r.score_components) ? r.score_components : []).map((c) => ({
      key: c.key, score: num(c.score), maxScore: num(c.max_score),
      available: Boolean(c.available), value: num(c.value), basis: c.basis ?? null,
    })),
  }))
  return {
    rows,
    note: payload?.note ?? null,
    quantityQuintals: num(payload?.quantity_quintals),
    transportCostPerQuintal: num(payload?.transport_cost_per_quintal),
    transportRatePerQuintalPerKm: num(payload?.transport_rate_per_quintal_per_km),
  }
}

/** ClimateStressResponse from GET /environment/climate-stress. */
export function normaliseClimateStress(payload) {
  const r = payload || {}
  if (r.score === null || r.score === undefined) return null
  return {
    score: num(r.score),
    band: r.band ?? null,
    windowDays: num(r.window_days) ?? 30,
    asOf: r.as_of ? String(r.as_of).slice(0, 10) : null,
    season: r.season ?? {},
    components: (Array.isArray(r.components) ? r.components : []).map((c) => ({
      key: c.key, score: num(c.score), maxScore: num(c.max_score),
      available: Boolean(c.available), value: num(c.value),
      normal: num(c.normal), unit: c.unit ?? null,
      detailEn: c.detail_en ?? '', detailHi: c.detail_hi ?? '',
    })),
    recent: r.recent ?? {},
    normal: r.normal ?? {},
    rainfallAnomalyPercent: num(r.rainfall_anomaly_percent),
    temperatureAnomalyC: num(r.temperature_anomaly_c),
    confidence: r.confidence ?? 'low',
    status: r.status ?? null,
    explanationEn: r.explanation_en ?? '',
    explanationHi: r.explanation_hi ?? '',
    method: r.method ?? '',
  }
}

/** EnvironmentImpactResponse {status, latest_weather_date, windows:[{days, rainfall_total_mm, rainy_days, heavy_rain_days, average_temperature_mean_c, average_temperature_max_c, heat_days_above_40c}], feature_importance, explanation} */
export function normaliseEnvironment(payload) {
  const r = payload || {}
  const windows = Array.isArray(r.windows) ? r.windows : []
  const byDays = (days) => windows.find((w) => Number(w.days) === days) || {}
  const w7 = byDays(7)
  const w30 = byDays(30)
  const w90 = byDays(90)
  return {
    status: r.status ?? null,
    latestWeatherDate: r.latest_weather_date ? String(r.latest_weather_date).slice(0, 10) : null,
    rainfall7dMm: num(w7.rainfall_total_mm),
    rainfall30dMm: num(w30.rainfall_total_mm),
    rainfall90dMm: num(w90.rainfall_total_mm),
    avgTempC: num(w30.average_temperature_mean_c, w7.average_temperature_mean_c),
    avgTempMaxC: num(w30.average_temperature_max_c, w7.average_temperature_max_c),
    rainyDays30: num(w30.rainy_days),
    heavyRainDays30: num(w30.heavy_rain_days),
    heatDays30: num(w30.heat_days_above_40c),
    // Not supplied by the backend yet; kept null rather than fabricated.
    tempAnomalyC: null,
    rainAnomalyPct: null,
    season: null,
    drivers: asList(r.feature_importance ?? []).map((d) => ({
      label: d.label ?? d.feature ?? d.name,
      weight: num(d.weight, d.importance, d.value) ?? 0,
    })).filter((d) => d.label),
    summary: r.explanation ?? r.summary ?? null,
  }
}

/** GET /model/metrics returns list[ModelMetricOut]; pick the first (latest) row. */
export function normaliseMetrics(payload) {
  const rows = asList(payload)
  const r = rows[0] ?? (Array.isArray(payload) ? null : payload)
  if (!r || typeof r !== 'object' || (!r.model_version && r.mae == null && r.mape_percent == null)) {
    return null
  }
  return {
    model: r.model_version ?? r.model ?? '—',
    mae: num(r.mae),
    rmse: num(r.rmse),
    mape: num(r.mape_percent, r.mape),
    sampleSize: num(r.sample_size),
    horizonDays: num(r.horizon_days),
    evaluatedAt: r.evaluated_at ? String(r.evaluated_at).slice(0, 10) : null,
  }
}

const PERISHABILITY = ['low', 'medium', 'high']

/**
 * Build the exact SellHoldRequest body (backend/app/schemas/api.py).
 * form: {quantity, storagePerQuintalPerDay, transportNow, transportLater, spoilagePercentPerDay}
 * ctx:  {currentPrice, forecastEnd:{price,lower,upper}, horizonDays, perishability}
 * Optional fields are omitted so backend defaults apply: transport later
 * defaults to transport now; spoilage defaults by perishability; forecast
 * bounds are sent only as a pair.
 */
export function buildSellHoldRequest(form, ctx) {
  const body = {
    quantity_quintals: Number(form.quantity),
    current_price_per_quintal: Number(ctx.currentPrice),
    forecast_price_per_quintal: Number(ctx.forecastEnd.price),
    days_to_hold: Number(ctx.horizonDays),
    storage_cost_per_quintal_per_day: Number(form.storagePerQuintalPerDay || 0),
    transport_cost_now_total: Number(form.transportNow || 0),
    perishability: PERISHABILITY.includes(ctx.perishability) ? ctx.perishability : 'medium',
  }
  const lower = num(ctx.forecastEnd.lower)
  const upper = num(ctx.forecastEnd.upper)
  if (lower !== null && upper !== null && lower <= upper) {
    body.forecast_lower_per_quintal = lower
    body.forecast_upper_per_quintal = upper
  }
  if (form.transportLater !== '' && form.transportLater != null) {
    body.transport_cost_later_total = Number(form.transportLater)
  }
  if (form.spoilagePercentPerDay !== '' && form.spoilagePercentPerDay != null) {
    body.spoilage_percent_per_day = Number(form.spoilagePercentPerDay)
  }
  return body
}

/** SellHoldResponse -> UI decision. Recommendation stays a code; the UI
 *  localises sell_now | lean_sell_now | uncertain | hold_may_be_beneficial. */
export function normaliseSellHold(r) {
  return {
    recommendation: r.recommendation,
    sellNow: num(r.revenue_sell_now),
    hold: num(r.revenue_hold_expected),
    holdLower: num(r.revenue_hold_lower),
    holdUpper: num(r.revenue_hold_upper),
    gain: num(r.net_gain_expected),
    gainLower: num(r.net_gain_lower),
    gainUpper: num(r.net_gain_upper),
    gainPerQuintal: num(r.net_gain_per_quintal_expected),
    breakEvenPrice: num(r.break_even_forecast_price_per_quintal),
    storageCostTotal: num(r.storage_cost_total),
    expectedSpoilageQuintals: num(r.expected_spoilage_quintals),
    remainingQuantityQuintals: num(r.remaining_quantity_quintals),
    explanation: r.explanation ?? null,
    warnings: Array.isArray(r.warnings) ? r.warnings : [],
    disclaimer: r.disclaimer ?? null,
    sample: false,
  }
}

export const api = {
  health: () => request('/health', { timeout: 3000 }),
  states: () => request('/api/v1/states'),
  crops: () => request('/api/v1/crops'),
  // GET /api/v1/markets?state_id=&district_id=&crop_id=  (integer IDs)
  markets: ({ stateId, districtId, cropId } = {}) =>
    request(`/api/v1/markets${buildQuery({ state_id: stateId, district_id: districtId, crop_id: cropId })}`),
  history: (cropId, marketId) =>
    request(`/api/v1/prices/history${buildQuery({ crop_id: cropId, market_id: marketId })}`),
  forecast: (cropId, marketId, horizonDays) =>
    request(`/api/v1/forecast${buildQuery({ crop_id: cropId, market_id: marketId, horizon_days: horizonDays })}`),
  compare: (cropId, marketId, opts = {}) =>
    request(`/api/v1/markets/compare${buildQuery({
      crop_id: cropId, market_id: marketId,
      quantity_quintals: opts.quantityQuintals,
      transport_cost_per_quintal: opts.transportCostPerQuintal,
      transport_rate_per_quintal_per_km: opts.transportRatePerQuintalPerKm,
    })}`),
  environment: (cropId, marketId) =>
    request(`/api/v1/environment/impact${buildQuery({ crop_id: cropId, market_id: marketId })}`),
  climateStress: (cropId, marketId) =>
    request(`/api/v1/environment/climate-stress${buildQuery({ crop_id: cropId, market_id: marketId })}`),
  metrics: (cropId, horizonDays) =>
    request(`/api/v1/model/metrics${buildQuery({ crop_id: cropId, horizon_days: horizonDays })}`),
  sellHold: (body) =>
    request('/api/v1/decision/sell-hold', { method: 'POST', body: JSON.stringify(body) }),
}
