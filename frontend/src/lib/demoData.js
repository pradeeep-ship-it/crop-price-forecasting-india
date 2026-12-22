// Clearly-labelled SAMPLE data, used only when the backend API is unreachable.
// Nothing here is a real mandi price or forecast.

export const DEMO_STATES = [
  { id: 'uttar-pradesh', name: 'Uttar Pradesh' },
  { id: 'bihar', name: 'Bihar' },
  { id: 'haryana', name: 'Haryana' },
  { id: 'punjab', name: 'Punjab' },
]

const DEMO_PERISHABILITY = { wheat: 'low', paddy: 'low', potato: 'medium', onion: 'medium', maize: 'low', mustard: 'low' }
export const DEMO_CROPS = ['wheat', 'paddy', 'potato', 'onion', 'maize', 'mustard'].map((id) => ({
  id,
  name: id[0].toUpperCase() + id.slice(1),
  perishability: DEMO_PERISHABILITY[id],
}))

const MARKETS = {
  'uttar-pradesh': ['Lucknow', 'Kanpur', 'Agra', 'Meerut'],
  bihar: ['Patna', 'Muzaffarpur', 'Gaya', 'Bhagalpur'],
  haryana: ['Karnal', 'Hisar', 'Ambala', 'Rohtak'],
  punjab: ['Ludhiana', 'Amritsar', 'Patiala', 'Jalandhar'],
}

const BASE_PRICE = { wheat: 2450, paddy: 2320, potato: 1450, onion: 2100, maize: 2250, mustard: 5650 }

export const demoMarkets = (stateId) =>
  (MARKETS[stateId] || MARKETS['uttar-pradesh']).map((name) => ({
    id: `${stateId}-${name.toLowerCase()}`,
    name: `${name} (sample)`,
  }))

const seedFrom = (str) => [...str].reduce((a, c) => a + c.charCodeAt(0), 0)
const iso = (d) => d.toISOString().slice(0, 10)

export function demoSeries(cropId, marketId, horizon) {
  const base = BASE_PRICE[cropId] || 2200
  const seed = seedFrom(`${cropId}-${marketId}`)
  const drift = ((seed % 9) - 3) / 1000 // -0.3%..+0.5% per day, sample only
  const today = new Date()
  const history = []
  for (let i = 59; i >= 0; i--) {
    const d = new Date(today)
    d.setDate(d.getDate() - i)
    const wave = Math.sin((59 - i + seed) / 6) * base * 0.025
    const price = Math.round(base * (1 - drift * i) + wave)
    history.push({ date: iso(d), price })
  }
  const last = history[history.length - 1].price
  const forecast = []
  for (let i = 1; i <= horizon; i++) {
    const d = new Date(today)
    d.setDate(d.getDate() + i)
    const price = Math.round(last * (1 + drift * i) + Math.sin((i + seed) / 6) * base * 0.012)
    const spread = price * (0.02 + i * 0.0015)
    forecast.push({
      date: iso(d),
      price,
      lower: Math.round(price - spread),
      upper: Math.round(price + spread),
    })
  }
  return { history, forecast, last }
}

export function demoComparison(stateId, cropId, currentPrice) {
  return demoMarkets(stateId).map((m, i) => {
    const price = Math.round(currentPrice * (1 + [0, 0.018, -0.012, 0.031][i]))
    const distanceKm = [0, 38, 64, 92][i]
    const transportPerQuintal = Math.round(distanceKm * 0.9)
    const netPrice = price - transportPerQuintal
    return {
      id: m.id,
      name: m.name,
      price,
      distanceKm,
      netPrice,
      transportPerQuintal,
      trendPercent30d: [1.2, 2.4, -0.8, 3.1][i],
      score: Math.round(92 - i * 7 - distanceKm / 12),
      priceBasis: 'net',
      scoreComponents: [],
    }
  }).sort((a, b) => b.netPrice - a.netPrice)
}

export function demoEnvironment(cropId, marketId) {
  const seed = seedFrom(`${cropId}-${marketId}`)
  return {
    rainfall7dMm: 4 + (seed % 18),
    rainfall30dMm: 28 + (seed % 55),
    rainfall90dMm: 90 + (seed % 140),
    rainyDays30: 2 + (seed % 8),
    heavyRainDays30: seed % 2,
    heatDays30: 0,
    latestWeatherDate: null,
    avgTempC: 19 + (seed % 9),
    tempAnomalyC: Number((((seed % 30) - 12) / 10).toFixed(1)),
    rainAnomalyPct: (seed % 45) - 18,
    season: 'Rabi (sample)',
    drivers: [
      { label: 'Recent price trend', weight: 0.34 },
      { label: 'Seasonality', weight: 0.22 },
      { label: 'Rainfall (30-day)', weight: 0.18 },
      { label: 'Temperature anomaly', weight: 0.14 },
      { label: 'Nearby mandi prices', weight: 0.12 },
    ],
    summary:
      'Sample explanation: recent rainfall and temperature are shown here to preview how environmental drivers will be explained once live weather and model data are connected.',
  }
}

export const DEMO_METRICS = { model: 'XGBoost (sample)', mae: null, rmse: null, mape: null, sampleSize: null }

export function demoClimateStress(cropId, marketId) {
  const seed = seedFrom(`${cropId}-${marketId}`)
  const score = 28 + (seed % 40)
  return {
    score,
    band: score < 50 ? 'moderate' : 'high',
    windowDays: 30,
    asOf: null,
    season: { crop_season: 'Rabi', crop_season_hi: 'रबी', climate_season: 'Winter', climate_season_hi: 'सर्दी' },
    components: [
      { key: 'rainfall_stress', score: 12, maxScore: 35, available: true, detailEn: 'Sample rainfall deviation.', detailHi: 'नमूना वर्षा अंतर।' },
      { key: 'heat_stress', score: 4, maxScore: 25, available: true, detailEn: 'Sample heat component.', detailHi: 'नमूना गर्मी घटक।' },
      { key: 'temperature_anomaly_stress', score: 8, maxScore: 20, available: true, detailEn: 'Sample temperature anomaly.', detailHi: 'नमूना तापमान अंतर।' },
      { key: 'heavy_rain_stress', score: 0, maxScore: 20, available: true, detailEn: 'Sample heavy-rain component.', detailHi: 'नमूना भारी वर्षा घटक।' },
    ],
    recent: {}, normal: { baseline_years: 0 },
    confidence: 'low', status: 'partial',
    explanationEn: 'Sample Climate Stress Index for interface preview only. It describes recent weather and does not prove weather caused any price change.',
    explanationHi: 'यह केवल इंटरफ़ेस दिखाने के लिए नमूना जलवायु तनाव सूचकांक है। यह हाल के मौसम का वर्णन है, भाव का कारण सिद्ध नहीं करता।',
    method: 'Sample data.',
  }
}
