import assert from 'node:assert/strict'
import test from 'node:test'
import {
  api, buildSellHoldRequest, normaliseClimateStress, normaliseComparison,
  normaliseEnvironment,
  normaliseForecast, normaliseHistory, normaliseMetrics, normaliseOption,
  normaliseSellHold,
} from '../src/lib/api.js'

// Payloads below mirror backend/app/schemas/api.py exactly.

test('normaliseOption preserves live integer IDs and Hindi names', () => {
  const crop = normaliseOption({ id: 3, name: 'Potato', name_hi: 'आलू', perishability: 'medium' })
  assert.equal(crop.id, 3)
  assert.equal(crop.nameHi, 'आलू')
  assert.equal(crop.perishability, 'medium')
})

test('normaliseHistory reads PriceHistoryResponse.prices', () => {
  const rows = normaliseHistory({
    crop_id: 1, market_id: 2, count: 2,
    prices: [
      { price_date: '2026-12-20', modal_price: 1200, min_price: 1100, max_price: 1300, arrivals_quintals: 50, source: 'agmarknet' },
      { price_date: '2026-12-19', modal_price: 1150, source: 'agmarknet' },
    ],
  })
  assert.deepEqual(rows.map((r) => [r.date, r.price]), [['2026-12-19', 1150], ['2026-12-20', 1200]])
  assert.equal(rows[1].arrivalsQuintals, 50)
})

test('normaliseForecast reads ForecastResponse.forecasts and meta', () => {
  const { points, meta } = normaliseForecast({
    crop_id: 1, market_id: 2, horizon_days: 7, count: 1,
    forecasts: [{
      target_date: '2026-12-27', horizon_days: 7, predicted_price: 1320,
      lower_price: 1240, upper_price: 1410, model_version: 'v1',
      generated_at: '2026-12-21T00:00:00Z',
    }],
  })
  assert.deepEqual(points[0], {
    date: '2026-12-27', price: 1320, lower: 1240, upper: 1410,
    horizonDays: 7, modelVersion: 'v1', generatedAt: '2026-12-21T00:00:00Z',
  })
  assert.equal(meta.horizonDays, 7)
  assert.equal(meta.modelVersion, 'v1')
})

test('normaliseComparison reads MarketCompareResponse.markets, net not invented', () => {
  const { rows, note } = normaliseComparison({
    crop_id: 1, reference_market_id: 2, count: 1, note: 'Headline modal prices only.',
    markets: [{
      market_id: 5, market_name: 'Aligarh', state_id: 1, district_id: null,
      latest_price_date: '2026-12-20', latest_modal_price: 1350,
      distance_km_from_reference: 83.2,
    }],
  })
  assert.equal(rows[0].id, 5)
  assert.equal(rows[0].name, 'Aligarh')
  assert.equal(rows[0].price, 1350)
  assert.equal(rows[0].distanceKm, 83.2)
  assert.equal(rows[0].netPrice, null)
  assert.match(note, /Headline/)
})

test('normaliseEnvironment maps windows by days', () => {
  const env = normaliseEnvironment({
    crop_id: 1, market_id: 2, status: 'partial', latest_weather_date: '2026-12-20',
    windows: [
      { days: 7, records: 7, rainfall_total_mm: 5, rainy_days: 1, heavy_rain_days: 0, average_temperature_mean_c: 17, average_temperature_max_c: 24, heat_days_above_40c: 0 },
      { days: 30, records: 30, rainfall_total_mm: 42, rainy_days: 4, heavy_rain_days: 1, average_temperature_mean_c: 18.5, average_temperature_max_c: 26, heat_days_above_40c: 2 },
      { days: 90, records: 90, rainfall_total_mm: 210, rainy_days: 15, heavy_rain_days: 3, average_temperature_mean_c: 24, average_temperature_max_c: 32, heat_days_above_40c: 9 },
    ],
    feature_importance: [{ feature: 'rainfall_30d', importance: 0.18 }],
    explanation: 'Recent rainfall context.',
  })
  assert.equal(env.rainfall7dMm, 5)
  assert.equal(env.rainfall30dMm, 42)
  assert.equal(env.rainfall90dMm, 210)
  assert.equal(env.avgTempC, 18.5)
  assert.equal(env.rainyDays30, 4)
  assert.equal(env.heavyRainDays30, 1)
  assert.equal(env.heatDays30, 2)
  assert.equal(env.tempAnomalyC, null)
  assert.deepEqual(env.drivers, [{ label: 'rainfall_30d', weight: 0.18 }])
  assert.equal(env.summary, 'Recent rainfall context.')
})

test('normaliseMetrics reads list[ModelMetricOut], empty list -> null', () => {
  assert.equal(normaliseMetrics([]), null)
  const m = normaliseMetrics([{
    id: 1, model_version: 'xgb-v1', crop_id: 1, horizon_days: 14,
    mae: 42, rmse: 58, mape_percent: 3.5, sample_size: 100,
    evaluated_at: '2026-12-21T00:00:00Z', notes: null,
  }])
  assert.deepEqual(m, {
    model: 'xgb-v1', mae: 42, rmse: 58, mape: 3.5,
    sampleSize: 100, horizonDays: 14, evaluatedAt: '2026-12-21',
  })
})

test('buildSellHoldRequest emits exact SellHoldRequest fields and omits blanks', () => {
  const body = buildSellHoldRequest(
    { quantity: '20', storagePerQuintalPerDay: '2', transportNow: '2500', transportLater: '', spoilagePercentPerDay: '' },
    { currentPrice: 1200, forecastEnd: { price: 1320, lower: 1240, upper: 1410 }, horizonDays: 14, perishability: 'medium' },
  )
  assert.deepEqual(body, {
    quantity_quintals: 20,
    current_price_per_quintal: 1200,
    forecast_price_per_quintal: 1320,
    days_to_hold: 14,
    storage_cost_per_quintal_per_day: 2,
    transport_cost_now_total: 2500,
    perishability: 'medium',
    forecast_lower_per_quintal: 1240,
    forecast_upper_per_quintal: 1410,
  })

  const withOptionals = buildSellHoldRequest(
    { quantity: 10, storagePerQuintalPerDay: 0, transportNow: 1000, transportLater: '1500', spoilagePercentPerDay: '0.5' },
    { currentPrice: 1200, forecastEnd: { price: 1320, lower: null, upper: null }, horizonDays: 7, perishability: 'bogus' },
  )
  assert.equal(withOptionals.transport_cost_later_total, 1500)
  assert.equal(withOptionals.spoilage_percent_per_day, 0.5)
  assert.equal(withOptionals.perishability, 'medium')
  assert.ok(!('forecast_lower_per_quintal' in withOptionals))
})

test('normaliseSellHold maps SellHoldResponse fields and recommendation code', () => {
  const d = normaliseSellHold({
    recommendation: 'hold_may_be_beneficial', explanation: 'Gain clears costs.',
    warnings: [], quantity_quintals: 20, remaining_quantity_quintals: 19.9,
    spoilage_percent_per_day: 0.2, expected_spoilage_quintals: 0.1,
    revenue_sell_now: 21500, revenue_hold_expected: 24000,
    revenue_hold_lower: 22500, revenue_hold_upper: 25500,
    net_gain_expected: 2500, net_gain_lower: 1000, net_gain_upper: 4000,
    net_gain_per_quintal_expected: 125, storage_cost_total: 560,
    transport_cost_now_total: 2500, transport_cost_later_total: 2500,
    break_even_forecast_price_per_quintal: 1195.5, currency: 'INR',
    disclaimer: 'Decision support only.',
  })
  assert.equal(d.recommendation, 'hold_may_be_beneficial')
  assert.equal(d.sellNow, 21500)
  assert.equal(d.hold, 24000)
  assert.equal(d.gain, 2500)
  assert.equal(d.gainLower, 1000)
  assert.equal(d.breakEvenPrice, 1195.5)
  assert.equal(d.sample, false)
})

test('api client sends backend query parameter names with integer IDs', async () => {
  const calls = []
  const originalFetch = globalThis.fetch
  globalThis.fetch = async (url, options) => {
    calls.push({ url: String(url), options })
    return { ok: true, json: async () => [] }
  }
  try {
    await api.markets({ stateId: 1, cropId: 3 })
    await api.forecast(3, 5, 14)
    await api.metrics(3, 14)
    await api.history(3, 5)
    await api.compare(3, 5)
    await api.environment(3, 5)
  } finally {
    globalThis.fetch = originalFetch
  }
  assert.match(calls[0].url, /\/api\/v1\/markets\?state_id=1&crop_id=3$/)
  assert.match(calls[1].url, /\/api\/v1\/forecast\?crop_id=3&market_id=5&horizon_days=14$/)
  assert.match(calls[2].url, /\/api\/v1\/model\/metrics\?crop_id=3&horizon_days=14$/)
  assert.match(calls[3].url, /\/api\/v1\/prices\/history\?crop_id=3&market_id=5$/)
  assert.match(calls[4].url, /\/api\/v1\/markets\/compare\?crop_id=3&market_id=5$/)
  assert.match(calls[5].url, /\/api\/v1\/environment\/impact\?crop_id=3&market_id=5$/)
})

test('api client surfaces backend error code/message (501 forecast)', async () => {
  const originalFetch = globalThis.fetch
  globalThis.fetch = async () => ({
    ok: false, status: 501,
    json: async () => ({ detail: { code: 'forecast_not_available', message: 'No forecast yet.' } }),
  })
  try {
    await assert.rejects(api.forecast(1, 1, 30), (e) => {
      assert.equal(e.status, 501)
      assert.equal(e.code, 'forecast_not_available')
      assert.equal(e.message, 'No forecast yet.')
      return true
    })
  } finally {
    globalThis.fetch = originalFetch
  }
})

test('normaliseComparison maps net score fields; normaliseClimateStress maps components', () => {
  const { rows, note } = normaliseComparison({
    note: 'Ranked by estimated net price.',
    quantity_quintals: 20, transport_rate_per_quintal_per_km: 1,
    markets: [{
      market_id: 5, market_name: 'Aligarh', latest_modal_price: 1350,
      latest_price_date: '2026-12-20', distance_km_from_reference: 80,
      estimated_transport_cost_per_quintal: 90,
      estimated_net_price_per_quintal: 1260, estimated_net_total: 25200,
      trend_percent_30d: 2.5, volatility_cv_90d: 0.08, observations_90d: 40,
      net_mandi_score: 81.2, price_basis: 'net', rank: 1,
      score_components: [{ key: 'price', score: 50, max_score: 50, available: true, value: 1260, basis: 'net' }],
    }],
  })
  assert.equal(rows[0].netPrice, 1260)
  assert.equal(rows[0].netTotal, 25200)
  assert.equal(rows[0].score, 81.2)
  assert.equal(rows[0].priceBasis, 'net')
  assert.equal(rows[0].scoreComponents[0].key, 'price')
  assert.match(note, /net price/)

  const climate = normaliseClimateStress({
    score: 42.5, band: 'moderate', window_days: 30, as_of: '2026-12-03',
    season: { crop_season: 'Rabi' },
    components: [{ key: 'heat_stress', score: 5, max_score: 25, available: true,
      value: 0, normal: null, unit: 'days', detail_en: 'No heat days.', detail_hi: 'गर्म दिन नहीं।' }],
    normal: { baseline_years: 5 }, confidence: 'high', status: 'ok',
    explanation_en: 'Descriptive only.', explanation_hi: 'केवल वर्णन।', method: '...',
  })
  assert.equal(climate.score, 42.5)
  assert.equal(climate.components[0].detailHi, 'गर्म दिन नहीं।')
  assert.equal(normaliseClimateStress({ score: null }), null)
})

test('api compare/climateStress send transport and climate query params', async () => {
  const calls = []
  const originalFetch = globalThis.fetch
  globalThis.fetch = async (url) => {
    calls.push(String(url))
    return { ok: true, json: async () => ({}) }
  }
  try {
    await api.compare(1, 2, { quantityQuintals: 20, transportRatePerQuintalPerKm: 1.5 })
    await api.climateStress(1, 2)
  } finally {
    globalThis.fetch = originalFetch
  }
  assert.match(calls[0], /quantity_quintals=20/)
  assert.match(calls[0], /transport_rate_per_quintal_per_km=1\.5/)
  assert.match(calls[1], /\/api\/v1\/environment\/climate-stress\?crop_id=1&market_id=2$/)
})
