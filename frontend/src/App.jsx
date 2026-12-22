import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Area, CartesianGrid, ComposedChart, Legend, Line,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import {
  api, apiBaseUrl, asList, buildSellHoldRequest, normaliseClimateStress,
  normaliseComparison, normaliseEnvironment, normaliseForecast,
  normaliseHistory, normaliseMetrics, normaliseOption, normaliseSellHold,
} from './lib/api'
import {
  DEMO_CROPS, DEMO_METRICS, DEMO_STATES,
  demoClimateStress, demoComparison, demoEnvironment, demoMarkets, demoSeries,
} from './lib/demoData'
import { cropNames, t } from './lib/i18n'
import { buildSpeechSummary, speakSummary, stopSpeaking } from './lib/voice'

const inr = (v) =>
  v === null || v === undefined || Number.isNaN(Number(v))
    ? '—'
    : `₹${Math.round(Number(v)).toLocaleString('en-IN')}`

const pct = (v) => (v === null || v === undefined ? '—' : `${v >= 0 ? '+' : ''}${v.toFixed(1)}%`)

function Card({ title, children, className = '' }) {
  return (
    <section className={`rounded-3xl bg-white p-4 shadow-sm ring-1 ring-emerald-900/5 sm:p-5 ${className}`}>
      {title && <h2 className="mb-3 text-base font-bold text-emerald-950 sm:text-lg">{title}</h2>}
      {children}
    </section>
  )
}

function Select({ label, value, onChange, options, disabled }) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs font-semibold tracking-wide text-emerald-900/70 uppercase">{label}</span>
      <select
        value={value}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-xl border border-emerald-900/15 bg-white px-3 py-2.5 text-sm font-medium shadow-sm outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-200 disabled:opacity-50"
      >
        {options.map((o) => (
          <option key={o.id} value={o.id}>{o.label ?? o.name}</option>
        ))}
      </select>
    </label>
  )
}

function Kpi({ label, value, sub, accent }) {
  return (
    <div className="rounded-3xl bg-white p-4 shadow-sm ring-1 ring-emerald-900/5">
      <p className="text-xs font-semibold tracking-wide text-emerald-900/60 uppercase">{label}</p>
      <p className={`mt-1 text-2xl font-extrabold ${accent || 'text-emerald-950'}`}>{value}</p>
      {sub && <p className="mt-0.5 text-xs text-slate-500">{sub}</p>}
    </div>
  )
}

export default function App() {
  const [lang, setLang] = useState('en')
  const L = t[lang]

  const [mode, setMode] = useState('loading') // loading | live | demo
  const [demoReason, setDemoReason] = useState('unavailable') // unavailable | empty-catalog
  const [states, setStates] = useState(DEMO_STATES)
  const [crops, setCrops] = useState(DEMO_CROPS)
  const [markets, setMarkets] = useState([])
  const [stateId, setStateId] = useState(DEMO_STATES[0].id)
  const [cropId, setCropId] = useState('wheat')
  const [marketId, setMarketId] = useState('')
  const [horizon, setHorizon] = useState(14)

  const [history, setHistory] = useState([])
  const [forecast, setForecast] = useState([])
  const [comparison, setComparison] = useState([])
  const [env, setEnv] = useState(null)
  const [climate, setClimate] = useState(null)
  const [compareNote, setCompareNote] = useState(null)
  const [compareForm, setCompareForm] = useState({
    quantity: '', transportPerQuintal: '', transportPerKm: '',
  })
  const [appliedCompare, setAppliedCompare] = useState({})
  const [voiceState, setVoiceState] = useState('idle') // idle | speaking | unsupported
  const [metrics, setMetrics] = useState(null)
  const [freshness, setFreshness] = useState(null)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState(null)

  // storage is ₹ per quintal per day (backend unit); transportLater/spoilage
  // blank = backend defaults (same transport; crop perishability spoilage).
  const [form, setForm] = useState({
    quantity: 20, storagePerQuintalPerDay: 2, transportNow: 2500,
    transportLater: '', spoilagePercentPerDay: '',
  })
  const [decision, setDecision] = useState(null)
  const [deciding, setDeciding] = useState(false)

  const cropLabel = useCallback(
    (c) => (lang === 'hi' && c.nameHi)
      || cropNames[String(c.name).toLowerCase()]?.[lang]
      || cropNames[String(c.id).toLowerCase()]?.[lang]
      || c.name,
    [lang],
  )
  const optionLabel = useCallback(
    (o) => (lang === 'hi' && o.nameHi) || o.name,
    [lang],
  )
  const selectedCrop = crops.find((c) => String(c.id) === String(cropId))

  const loadDemoDashboard = useCallback((sId, cId, mId, h) => {
    const { history: hist, forecast: fc, last } = demoSeries(cId, mId || 'sample', h)
    setHistory(hist)
    setForecast(fc)
    setComparison(demoComparison(sId, cId, last))
    setCompareNote(null)
    setEnv(demoEnvironment(cId, mId || 'sample'))
    setClimate(demoClimateStress(cId, mId || 'sample'))
    setMetrics(DEMO_METRICS)
    setFreshness(null)
  }, [])

  // Initial connection: health + metadata, else clearly-labelled demo mode.
  const connect = useCallback(async () => {
    setBusy(true)
    setError(null)
    try {
      await api.health()
      const [s, c] = await Promise.allSettled([api.states(), api.crops()])
      const liveStates = s.status === 'fulfilled' ? asList(s.value).map(normaliseOption) : []
      const liveCrops = c.status === 'fulfilled' ? asList(c.value).map(normaliseOption) : []
      if (liveStates.length && liveCrops.length) {
        // Real integer IDs from the DB drive every later request.
        setStates(liveStates); setStateId(liveStates[0].id)
        setCrops(liveCrops); setCropId(liveCrops[0].id)
        setMode('live')
      } else {
        // Backend up but ingestion has not populated it: labelled demo data
        // is safer than sending demo string IDs to integer-ID endpoints.
        setStates(DEMO_STATES); setStateId(DEMO_STATES[0].id)
        setCrops(DEMO_CROPS); setCropId(DEMO_CROPS[0].id)
        setDemoReason('empty-catalog')
        setMode('demo')
      }
    } catch {
      setStates(DEMO_STATES); setStateId(DEMO_STATES[0].id)
      setCrops(DEMO_CROPS); setCropId(DEMO_CROPS[0].id)
      setDemoReason('unavailable')
      setMode('demo')
    } finally {
      setBusy(false)
    }
  }, [])

  useEffect(() => { connect() }, [connect])

  // Markets for the selected state/crop.
  useEffect(() => {
    if (mode === 'loading') return
    let cancelled = false
    ;(async () => {
      if (mode === 'demo') {
        const list = demoMarkets(stateId)
        if (!cancelled) { setMarkets(list); setMarketId((m) => (list.some((x) => String(x.id) === String(m)) ? m : list[0]?.id || '')) }
        return
      }
      try {
        const list = asList(await api.markets({ stateId, cropId })).map(normaliseOption)
        if (!cancelled) { setMarkets(list); setMarketId((m) => (list.some((x) => String(x.id) === String(m)) ? m : list[0]?.id || '')) }
      } catch (e) {
        if (!cancelled) { setMarkets([]); setMarketId(''); setError(e.message) }
      }
    })()
    return () => { cancelled = true }
  }, [mode, stateId, cropId])

  // Dashboard data for the selected market/horizon.
  useEffect(() => {
    if (mode === 'loading' || !marketId) return
    let cancelled = false
    setDecision(null)
    ;(async () => {
      setBusy(true)
      if (mode === 'demo') {
        loadDemoDashboard(stateId, cropId, marketId, horizon)
        setBusy(false)
        return
      }
      try {
        const [h, f, cmp, e, m, cs] = await Promise.allSettled([
          api.history(cropId, marketId),
          api.forecast(cropId, marketId, horizon),
          api.compare(cropId, marketId, appliedCompare),
          api.environment(cropId, marketId),
          api.metrics(cropId, horizon),
          api.climateStress(cropId, marketId),
        ])
        if (cancelled) return
        const notices = []
        if (h.status === 'fulfilled') {
          const rows = normaliseHistory(h.value)
          setHistory(rows)
          if (rows.length) setFreshness(rows.at(-1).date)
        } else { setHistory([]); notices.push(h.reason.message) }
        if (f.status === 'fulfilled') {
          const { points, meta } = normaliseForecast(f.value)
          setForecast(points)
          // Freshness = latest observed price date (history), falling back
          // to the forecast origin date. Never generated_at (model build time).
          if (meta.dataAsOf) setFreshness((prev) => prev || String(meta.dataAsOf).slice(0, 10))
        } else {
          // e.g. 501 forecast_not_available until ML training populates it.
          setForecast([])
          notices.push(f.reason.message)
        }
        if (cmp.status === 'fulfilled') {
          const normalised = normaliseComparison(cmp.value)
          setComparison(normalised.rows)
          setCompareNote(normalised.note)
        } else { setComparison([]); setCompareNote(null) }
        if (e.status === 'fulfilled') {
          setEnv(normaliseEnvironment(e.value))
        } else setEnv(null)
        if (m.status === 'fulfilled') {
          setMetrics(normaliseMetrics(m.value))
        } else setMetrics(null)
        if (cs.status === 'fulfilled') {
          setClimate(normaliseClimateStress(cs.value))
        } else setClimate(null)
        setError(notices.length ? [...new Set(notices)].join(' ') : null)
      } finally {
        if (!cancelled) setBusy(false)
      }
    })()
    return () => { cancelled = true }
  }, [mode, stateId, cropId, marketId, horizon, loadDemoDashboard, appliedCompare])

  const currentPrice = history.length ? history[history.length - 1].price : null
  const forecastEnd = forecast.length ? forecast[forecast.length - 1] : null
  const changePct =
    currentPrice && forecastEnd ? ((forecastEnd.price - currentPrice) / currentPrice) * 100 : null

  const chartData = useMemo(() => {
    const rows = history.slice(-45).map((r) => ({ date: r.date.slice(5), history: r.price }))
    forecast.forEach((r, i) => {
      rows.push({
        date: r.date.slice(5),
        forecast: r.price,
        band: r.lower !== null && r.upper !== null ? [r.lower, r.upper] : undefined,
        // bridge the two lines at the join point
        ...(i === 0 && currentPrice ? { history: currentPrice } : {}),
      })
    })
    return rows
  }, [history, forecast, currentPrice])

  function applyTransport(ev) {
    ev.preventDefault()
    const opts = {}
    if (compareForm.quantity !== '') opts.quantityQuintals = Number(compareForm.quantity)
    if (compareForm.transportPerQuintal !== '') opts.transportCostPerQuintal = Number(compareForm.transportPerQuintal)
    if (compareForm.transportPerKm !== '') opts.transportRatePerQuintalPerKm = Number(compareForm.transportPerKm)
    if (mode === 'demo') {
      // Sample-only recomputation with the user's own transport inputs.
      const flat = opts.transportCostPerQuintal ?? 0
      const rate = opts.transportRatePerQuintalPerKm ?? 0
      const hasTransport = opts.transportCostPerQuintal !== undefined
        || opts.transportRatePerQuintalPerKm !== undefined
      setComparison((rows) => rows.map((r) => {
        const transportPerQuintal = hasTransport
          ? Math.round(flat + rate * (r.distanceKm || 0)) : r.transportPerQuintal
        const netPrice = hasTransport ? r.price - transportPerQuintal : r.netPrice
        return {
          ...r, transportPerQuintal, netPrice,
          netTotal: opts.quantityQuintals && netPrice != null
            ? netPrice * opts.quantityQuintals : null,
        }
      }).sort((a, b) => (b.netPrice ?? -Infinity) - (a.netPrice ?? -Infinity)))
      return
    }
    setAppliedCompare(opts) // dashboard effect refetches with these inputs
  }

  const selectedMarket = markets.find((m) => String(m.id) === String(marketId))
  const speechText = buildSpeechSummary({
    lang,
    cropName: selectedCrop ? cropLabel(selectedCrop) : '',
    marketName: selectedMarket ? optionLabel(selectedMarket) : '',
    horizonDays: horizon,
    currentPrice,
    forecastPrice: forecastEnd?.price,
    forecastLower: forecastEnd?.lower,
    forecastUpper: forecastEnd?.upper,
    changePct,
    climateScore: climate?.score,
    climateBand: climate?.band,
    recommendationLabel: decision
      ? (L.recommendations?.[decision.recommendation] || decision.recommendation)
      : null,
    netGain: decision?.gain,
    isDemo: mode === 'demo',
  })

  function listen() {
    const result = speakSummary(speechText, lang, {
      onEnd: () => setVoiceState('idle'),
      onError: () => setVoiceState('idle'),
    })
    setVoiceState(result.ok ? 'speaking' : 'unsupported')
  }

  function stopListening() {
    stopSpeaking()
    setVoiceState('idle')
  }

  // Stop speech when the selection/language changes or on unmount.
  useEffect(() => () => stopSpeaking(), [])
  useEffect(() => { stopSpeaking() }, [lang, cropId, marketId, horizon])

  async function calculateDecision(ev) {
    ev.preventDefault()
    if (!currentPrice || !forecastEnd) return
    setDeciding(true)
    const body = buildSellHoldRequest(form, {
      currentPrice,
      forecastEnd,
      horizonDays: horizon,
      perishability: selectedCrop?.perishability,
    })
    try {
      if (mode !== 'live') throw new Error('demo')
      setDecision(normaliseSellHold(await api.sellHold(body)))
    } catch (e) {
      if (mode === 'live') {
        // Live validation/server error: show it, do not silently substitute
        // a sample calculation for a real request.
        setDecision(null)
        setError(e.message)
        return
      }
      // Local, clearly-labelled sample calculation in demo mode only,
      // using the same units as the backend (storage ₹/quintal/day).
      const qty = Number(form.quantity) || 0
      const transportNow = Number(form.transportNow || 0)
      const transportLater = form.transportLater === '' ? transportNow : Number(form.transportLater)
      const sellNow = currentPrice * qty - transportNow
      const hold = forecastEnd.price * qty
        - Number(form.storagePerQuintalPerDay || 0) * qty * horizon - transportLater
      const gain = hold - sellNow
      setDecision({
        recommendation: gain > sellNow * 0.02 ? 'hold_may_be_beneficial'
          : gain < 0 ? 'lean_sell_now' : 'uncertain',
        sellNow, hold, gain, explanation: null, warnings: [], sample: true,
      })
    } finally {
      setDeciding(false)
    }
  }

  return (
    <div className="mx-auto min-h-screen w-full max-w-6xl px-3 pb-10 sm:px-5">
      <header className="sticky top-0 z-10 -mx-3 bg-[#f4f7f0]/90 px-3 py-3 backdrop-blur sm:-mx-5 sm:px-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight text-emerald-950 sm:text-3xl">
              🌾 {L.appName}
            </h1>
            <p className="text-sm font-medium text-emerald-900">{L.tagline}</p>
            <p className="text-xs text-slate-500">{L.subtitle}</p>
          </div>
          <div className="flex shrink-0 overflow-hidden rounded-full ring-1 ring-emerald-900/15" role="group" aria-label="Language">
            {[['en', 'English'], ['hi', 'हिंदी']].map(([code, label]) => (
              <button
                key={code}
                onClick={() => setLang(code)}
                aria-pressed={lang === code}
                className={`px-3 py-1.5 text-sm font-semibold ${lang === code ? 'bg-emerald-700 text-white' : 'bg-white text-emerald-900'}`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
      </header>

      {mode === 'demo' && (
        <div role="alert" className="mb-4 rounded-2xl border border-amber-300 bg-amber-50 p-4 text-amber-950">
          <p className="font-bold">⚠️ {L.demoTitle}</p>
          <p className="mt-1 text-sm">{demoReason === 'empty-catalog' ? L.demoBodyEmpty : L.demoBody}</p>
          <p className="mt-1 text-xs text-amber-800">API: {apiBaseUrl}</p>
          <button onClick={connect} className="mt-2 rounded-full bg-amber-600 px-4 py-1.5 text-sm font-semibold text-white">
            {L.retry}
          </button>
        </div>
      )}
      {mode === 'live' && (
        <p className="mb-4 inline-flex items-center gap-2 rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-900">
          <span className="h-2 w-2 rounded-full bg-emerald-600" /> {L.liveTitle}
          {freshness && <span className="font-normal">· {L.dataFreshness}: {String(freshness).slice(0, 10)}</span>}
        </p>
      )}
      {error && mode === 'live' && (
        <div role="alert" className="mb-4 rounded-2xl border border-red-200 bg-red-50 p-3 text-sm text-red-900">{error}</div>
      )}

      <Card className="mb-4">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Select label={L.state} value={stateId} onChange={setStateId} options={states.map((o) => ({ ...o, label: optionLabel(o) }))} />
          <Select
            label={L.crop} value={cropId} onChange={setCropId}
            options={crops.map((c) => ({ ...c, label: cropLabel(c) }))}
          />
          <Select label={L.market} value={marketId} onChange={setMarketId} options={markets.map((o) => ({ ...o, label: optionLabel(o) }))} disabled={!markets.length} />
          <div>
            <span className="mb-1 block text-xs font-semibold tracking-wide text-emerald-900/70 uppercase">{L.horizon}</span>
            <div className="flex overflow-hidden rounded-xl ring-1 ring-emerald-900/15" role="group" aria-label={L.horizon}>
              {[7, 14, 30].map((h) => (
                <button
                  key={h}
                  onClick={() => setHorizon(h)}
                  aria-pressed={horizon === h}
                  className={`flex-1 px-2 py-2.5 text-sm font-semibold ${horizon === h ? 'bg-emerald-700 text-white' : 'bg-white text-emerald-900'}`}
                >
                  {h} {L.days}
                </button>
              ))}
            </div>
          </div>
        </div>
        {!markets.length && mode !== 'loading' && (
          <p className="mt-3 rounded-xl bg-slate-50 p-3 text-sm text-slate-600">{L.noMarkets}</p>
        )}
      </Card>

      {busy && mode === 'loading' ? (
        <div className="animate-pulse space-y-4" aria-label={L.loading}>
          <div className="h-24 rounded-3xl bg-white" /><div className="h-72 rounded-3xl bg-white" />
          <p className="text-center text-sm text-slate-500">{L.loading}</p>
        </div>
      ) : (
        <>
          <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Kpi label={L.currentPrice} value={inr(currentPrice)} sub={L.perQuintal} />
            <Kpi label={`${L.forecastPrice} (${horizon} ${L.days})`} value={inr(forecastEnd?.price)} sub={L.perQuintal} />
            <Kpi
              label={L.expectedChange} value={pct(changePct)}
              accent={changePct === null ? '' : changePct >= 0 ? 'text-emerald-700' : 'text-red-700'}
              sub={forecastEnd?.date || ''}
            />
            <Kpi
              label={L.forecastRange}
              value={forecastEnd?.lower != null ? `${inr(forecastEnd.lower)} – ${inr(forecastEnd.upper)}` : '—'}
              sub={mode === 'demo' ? L.sample : L.perQuintal}
            />
          </div>

          <Card className="mb-4">
            <div className="flex flex-wrap items-center gap-3">
              <button
                onClick={voiceState === 'speaking' ? stopListening : listen}
                className="rounded-full bg-emerald-700 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-800"
              >
                {voiceState === 'speaking' ? `⏹ ${L.stopListening}` : `🔊 ${L.listen}`}
              </button>
              {voiceState === 'speaking' && <span className="text-sm text-emerald-800" role="status">{L.listening}</span>}
              {voiceState === 'unsupported' && <span className="text-sm text-amber-800" role="alert">{L.voiceUnsupported}</span>}
            </div>
            <details className="mt-3">
              <summary className="cursor-pointer text-sm font-semibold text-emerald-900">{L.voiceSummary}</summary>
              <p className="mt-2 text-sm text-slate-600">{speechText}</p>
            </details>
          </Card>

          <Card title={`${L.chartTitle}${mode === 'demo' ? ` (${L.sample})` : ''}`} className="mb-4">
            {chartData.length ? (
              <div className="h-72 w-full sm:h-80">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={chartData} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} minTickGap={28} />
                    <YAxis tick={{ fontSize: 11 }} width={58} domain={['auto', 'auto']}
                      tickFormatter={(v) => `₹${Number(v).toLocaleString('en-IN')}`} />
                    <Tooltip formatter={(v, name) => [Array.isArray(v) ? `${inr(v[0])} – ${inr(v[1])}` : inr(v), name]} />
                    <Legend />
                    <Area dataKey="band" name={L.forecastRange} stroke="none" fill="#059669" fillOpacity={0.15} connectNulls />
                    <Line dataKey="history" name={L.history} stroke="#166534" strokeWidth={2.5} dot={false} connectNulls />
                    <Line dataKey="forecast" name={L.forecast} stroke="#d97706" strokeWidth={2.5} strokeDasharray="6 4" dot={false} connectNulls />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="rounded-xl bg-slate-50 p-4 text-sm text-slate-600">{L.noData}</p>
            )}
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card title={`🌦️ ${L.envTitle}${mode === 'demo' ? ` (${L.sample})` : ''}`}>
              <p className="mb-3 text-sm text-slate-600">{L.envBody}</p>
              {env ? (
                <>
                  <dl className="grid grid-cols-2 gap-3 text-sm">
                    {[
                      [L.rainfall7, env.rainfall7dMm != null ? `${env.rainfall7dMm} mm` : '—'],
                      [L.rainfall30, env.rainfall30dMm != null ? `${env.rainfall30dMm} mm` : '—'],
                      [L.rainfall90, env.rainfall90dMm != null ? `${env.rainfall90dMm} mm` : '—'],
                      [L.avgTemp, env.avgTempC != null ? `${env.avgTempC}°C` : '—'],
                      [L.rainyDays, env.rainyDays30 != null ? env.rainyDays30 : '—'],
                      [L.heavyRainDays, env.heavyRainDays30 != null ? env.heavyRainDays30 : '—'],
                      [L.heatDays, env.heatDays30 != null ? env.heatDays30 : '—'],
                      ...(env.season ? [[L.season, env.season]] : []),
                      ...(env.tempAnomalyC != null ? [[L.tempAnomaly, `${env.tempAnomalyC > 0 ? '+' : ''}${env.tempAnomalyC}°C`]] : []),
                      ...(env.rainAnomalyPct != null ? [[L.rainAnomaly, pct(env.rainAnomalyPct)]] : []),
                    ].map(([k, v]) => (
                      <div key={k} className="rounded-2xl bg-emerald-50 p-3">
                        <dt className="text-xs font-semibold text-emerald-900/60">{k}</dt>
                        <dd className="mt-0.5 font-bold text-emerald-950">{v}</dd>
                      </div>
                    ))}
                  </dl>
                  {env.drivers?.length > 0 && (
                    <div className="mt-4">
                      <h3 className="mb-2 text-sm font-bold">{L.drivers}</h3>
                      {env.drivers.map((d) => (
                        <div key={d.label} className="mb-1.5 flex items-center gap-2 text-xs">
                          <span className="w-36 shrink-0 text-slate-600">{d.label}</span>
                          <span className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100">
                            <span className="block h-full rounded-full bg-emerald-600"
                              style={{ width: `${Math.min(100, Math.max(0, d.weight * 100))}%` }} />
                          </span>
                          <span className="w-10 text-right font-semibold">{Math.round(d.weight * 100)}%</span>
                        </div>
                      ))}
                    </div>
                  )}
                  {env.latestWeatherDate && <p className="mt-3 text-xs text-slate-500">{L.weatherUpdated}: {env.latestWeatherDate}</p>}
                  {env.summary && <p className="mt-3 text-sm text-slate-600">{env.summary}</p>}
                </>
              ) : <p className="text-sm text-slate-500">{L.noData}</p>}
            </Card>

            <Card title={`🧺 ${L.sellHoldTitle}`}>
              <p className="mb-3 text-sm text-slate-600">{L.sellHoldBody}</p>
              <form onSubmit={calculateDecision} className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {[['quantity', L.quantity], ['storagePerQuintalPerDay', L.storage],
                  ['transportNow', L.transport], ['transportLater', L.transportLater],
                  ['spoilagePercentPerDay', L.spoilage]].map(([key, label]) => (
                  <label key={key} className="block">
                    <span className="mb-1 block text-xs font-semibold text-emerald-900/70">{label}</span>
                    <input
                      type="number" min="0" step="any"
                      required={key === 'quantity' || key === 'storagePerQuintalPerDay' || key === 'transportNow'}
                      value={form[key]}
                      onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                      className="w-full rounded-xl border border-emerald-900/15 px-3 py-2.5 text-sm shadow-sm outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-200"
                    />
                  </label>
                ))}
                <button
                  type="submit" disabled={deciding || !currentPrice || !forecastEnd}
                  className="rounded-xl bg-emerald-700 px-4 py-2.5 font-semibold text-white shadow-sm transition hover:bg-emerald-800 disabled:opacity-50 sm:col-span-2"
                >
                  {deciding ? L.calculating : L.calculate}
                </button>
              </form>
              {decision && (
                <div className="mt-4 rounded-2xl bg-emerald-50 p-4" role="status">
                  <p className="text-xs font-semibold tracking-wide text-emerald-900/60 uppercase">
                    {L.recommendation}{decision.sample ? ` (${L.sample})` : ''}
                  </p>
                  <p className="mt-1 text-lg font-extrabold text-emerald-950">{L.recommendations?.[decision.recommendation] || decision.recommendation}</p>
                  <dl className="mt-3 grid grid-cols-1 gap-2 text-sm sm:grid-cols-3">
                    <div><dt className="text-slate-500">{L.sellNowValue}</dt><dd className="font-bold">{inr(decision.sellNow)}</dd></div>
                    <div><dt className="text-slate-500">{L.holdValue}</dt><dd className="font-bold">{inr(decision.hold)}</dd></div>
                    <div>
                      <dt className="text-slate-500">{L.netGain}</dt>
                      <dd className={`font-bold ${decision.gain >= 0 ? 'text-emerald-700' : 'text-red-700'}`}>{inr(decision.gain)}</dd>
                    </div>
                  </dl>
                  {(decision.breakEvenPrice != null || decision.gainLower != null) && (
                    <dl className="mt-2 grid grid-cols-1 gap-2 text-sm sm:grid-cols-2">
                      {decision.breakEvenPrice != null && (
                        <div><dt className="text-slate-500">{L.breakEven}</dt><dd className="font-bold">{inr(decision.breakEvenPrice)} / {L.days === 'days' ? 'quintal' : 'क्विंटल'}</dd></div>
                      )}
                      {decision.gainLower != null && (
                        <div><dt className="text-slate-500">{L.gainRange}</dt><dd className="font-bold">{inr(decision.gainLower)} – {inr(decision.gainUpper)}</dd></div>
                      )}
                    </dl>
                  )}
                  {decision.explanation && <p className="mt-2 text-sm text-slate-600">{decision.explanation}</p>}
                  {decision.warnings?.length > 0 && (
                    <ul className="mt-2 list-disc pl-5 text-sm text-amber-800">
                      {decision.warnings.map((w) => <li key={w}>{w}</li>)}
                    </ul>
                  )}
                  {decision.disclaimer && <p className="mt-2 text-xs text-slate-500">{decision.disclaimer}</p>}
                </div>
              )}
            </Card>
          </div>

          {climate && (
            <Card title={`🌡️ ${L.climateTitle}${mode === 'demo' ? ` (${L.sample})` : ''}`} className="mt-4">
              <p className="mb-3 text-sm text-slate-600">{L.climateBody}</p>
              <div className="flex flex-wrap items-center gap-4">
                <div className="text-center">
                  <p className="text-4xl font-extrabold text-emerald-950">{Math.round(climate.score)}<span className="text-base font-semibold text-slate-500">/100</span></p>
                  <p className="text-sm font-bold text-emerald-800">{L.climateBands?.[climate.band] || climate.band}</p>
                </div>
                <div className="h-3 min-w-40 flex-1 overflow-hidden rounded-full bg-slate-100" role="img" aria-label={`${L.climateTitle}: ${Math.round(climate.score)}/100`}>
                  <div
                    className={`h-full rounded-full ${climate.score < 25 ? 'bg-emerald-500' : climate.score < 50 ? 'bg-amber-400' : climate.score < 75 ? 'bg-orange-500' : 'bg-red-600'}`}
                    style={{ width: `${Math.min(100, Math.max(0, climate.score))}%` }}
                  />
                </div>
                <p className="text-xs text-slate-500">
                  {climate.asOf && <>{L.climateAsOf}: {climate.asOf} · </>}
                  {L.climateConfidence}: {climate.confidence}
                  {climate.normal?.baseline_years != null && <> · {climate.normal.baseline_years} {L.baselineYears}</>}
                  {climate.season?.crop_season && <> · {lang === 'hi' ? climate.season.crop_season_hi : climate.season.crop_season}</>}
                </p>
              </div>
              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                {climate.components.map((c) => (
                  <div key={c.key} className="rounded-2xl bg-emerald-50 p-3">
                    <div className="flex items-baseline justify-between gap-2">
                      <h3 className="text-sm font-bold text-emerald-950">{L.climateComponents?.[c.key] || c.key}</h3>
                      <span className="text-sm font-extrabold text-emerald-900">
                        {c.available ? `${c.score}/${c.maxScore}` : '—'}
                      </span>
                    </div>
                    {c.available && (
                      <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-white">
                        <div className="h-full rounded-full bg-emerald-600"
                          style={{ width: `${Math.min(100, (c.score / c.maxScore) * 100)}%` }} />
                      </div>
                    )}
                    <p className="mt-1.5 text-xs text-slate-600">{lang === 'hi' ? c.detailHi : c.detailEn}</p>
                  </div>
                ))}
              </div>
              <p className="mt-3 text-sm text-slate-600">
                {lang === 'hi' ? climate.explanationHi : climate.explanationEn}
              </p>
            </Card>
          )}

          <Card title={`📍 ${L.comparisonTitle}${mode === 'demo' ? ` (${L.sample})` : ''}`} className="mt-4">
            <p className="mb-3 text-sm text-slate-600">{L.comparisonBody}</p>
            <form onSubmit={applyTransport} className="mb-3 grid grid-cols-1 gap-3 sm:grid-cols-4">
              {[['quantity', L.compareQuantity], ['transportPerQuintal', L.transportPerQuintal],
                ['transportPerKm', L.transportPerKm]].map(([key, label]) => (
                <label key={key} className="block">
                  <span className="mb-1 block text-xs font-semibold text-emerald-900/70">{label}</span>
                  <input
                    type="number" min="0" step="any" value={compareForm[key]}
                    onChange={(e) => setCompareForm({ ...compareForm, [key]: e.target.value })}
                    className="w-full rounded-xl border border-emerald-900/15 px-3 py-2.5 text-sm shadow-sm outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-200"
                  />
                </label>
              ))}
              <button type="submit"
                className="self-end rounded-xl bg-emerald-700 px-4 py-2.5 font-semibold text-white shadow-sm transition hover:bg-emerald-800">
                {L.applyTransport}
              </button>
            </form>
            <p className="mb-3 text-xs text-slate-500">{compareNote || L.netNoteDefault}</p>
            {comparison.length ? (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[680px] text-left text-sm">
                  <thead>
                    <tr className="border-b border-emerald-900/10 text-xs tracking-wide text-emerald-900/60 uppercase">
                      <th className="py-2 pr-3">{L.marketCol}</th>
                      <th className="py-2 pr-3">{L.priceCol}</th>
                      <th className="py-2 pr-3">{L.distanceCol}</th>
                      <th className="py-2 pr-3">{L.trendCol}</th>
                      <th className="py-2 pr-3">{L.netCol}</th>
                      <th className="py-2">{L.scoreCol}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparison.map((r, i) => (
                      <tr key={r.id} className={`border-b border-slate-100 ${i === 0 ? 'bg-emerald-50 font-semibold' : ''}`}>
                        <td className="py-2.5 pr-3">
                          {i === 0 ? '★ ' : ''}{r.name}
                          {r.priceDate && <span className="block text-xs font-normal text-slate-500">{r.priceDate}</span>}
                          {r.scoreComponents?.length > 0 && (
                            <span className="block text-xs font-normal text-slate-500">
                              {r.scoreComponents.filter((c) => c.available).map((c) =>
                                `${L.scoreComponents?.[c.key] || c.key} ${c.score}/${c.maxScore}`).join(' · ')}
                            </span>
                          )}
                        </td>
                        <td className="py-2.5 pr-3">{inr(r.price)}</td>
                        <td className="py-2.5 pr-3">{r.distanceKm != null ? `${r.distanceKm} km` : '—'}</td>
                        <td className="py-2.5 pr-3">{r.trendPercent30d != null ? pct(r.trendPercent30d) : '—'}</td>
                        <td className="py-2.5 pr-3 font-bold text-emerald-900">
                          {inr(r.netPrice)}
                          {r.netTotal != null && <span className="block text-xs font-normal text-slate-500">{L.netTotal}: {inr(r.netTotal)}</span>}
                        </td>
                        <td className="py-2.5 font-bold text-emerald-900">{r.score != null ? `${Math.round(r.score)}/100` : '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <p className="text-sm text-slate-500">{L.noData}</p>}
          </Card>

          {metrics && (
            <Card title={L.metricsTitle} className="mt-4">
              <div className="flex flex-wrap gap-x-8 gap-y-2 text-sm">
                <span>{L.model}: <strong>{metrics.model}</strong></span>
                <span>{L.mae}: <strong>{metrics.mae != null ? inr(metrics.mae) : '—'}</strong></span>
                <span>{L.rmse}: <strong>{metrics.rmse != null ? inr(metrics.rmse) : '—'}</strong></span>
                <span>{L.mape}: <strong>{metrics.mape != null ? `${metrics.mape}%` : '—'}</strong></span>
                {metrics.sampleSize != null && <span>{L.sampleSize}: <strong>{metrics.sampleSize}</strong></span>}
              </div>
            </Card>
          )}
        </>
      )}

      <footer className="mt-6 rounded-2xl bg-emerald-950 p-4 text-sm text-emerald-50">
        {L.disclaimer}
      </footer>
    </div>
  )
}
