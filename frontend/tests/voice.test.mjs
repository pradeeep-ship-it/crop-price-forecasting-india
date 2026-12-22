import assert from 'node:assert/strict'
import test from 'node:test'
import { buildSpeechSummary, speakSummary, speechSupported, stopSpeaking } from '../src/lib/voice.js'

const ctx = {
  lang: 'hi', cropName: 'आलू', marketName: 'Agra', horizonDays: 14,
  currentPrice: 1200, forecastPrice: 1320, forecastLower: 1240,
  forecastUpper: 1410, changePct: 10, climateScore: 42,
  climateBand: 'moderate', recommendationLabel: 'रोकना लाभदायक हो सकता है',
  netGain: 2500, isDemo: false,
}

test('buildSpeechSummary Hindi includes forecast, climate, guidance, disclaimer', () => {
  const text = buildSpeechSummary(ctx)
  assert.match(text, /आलू/)
  assert.match(text, /1,320 रुपये/)
  assert.match(text, /जलवायु तनाव सूचकांक 100 में से 42/)
  assert.match(text, /रोकना लाभदायक/)
  assert.match(text, /गारंटी नहीं/)
})

test('buildSpeechSummary English omits missing pieces and flags demo', () => {
  const text = buildSpeechSummary({
    lang: 'en', cropName: 'Wheat', marketName: 'Karnal', horizonDays: 7,
    currentPrice: 2450, forecastPrice: null, isDemo: true,
  })
  assert.match(text, /sample data/)
  assert.match(text, /2,450 rupees/)
  assert.doesNotMatch(text, /forecast price is/)
  assert.doesNotMatch(text, /climate stress/)
})

test('speakSummary uses hi-IN voice and handles unsupported gracefully', () => {
  class FakeUtterance { constructor(text) { this.text = text } }
  const spoken = []
  const synth = {
    speak: (u) => spoken.push(u),
    cancel: () => {},
    getVoices: () => [{ lang: 'en-IN' }, { lang: 'hi-IN' }],
  }
  const result = speakSummary('नमस्ते', 'hi', { synth, Utterance: FakeUtterance })
  assert.equal(result.ok, true)
  assert.equal(spoken[0].lang, 'hi-IN')
  assert.equal(spoken[0].voice.lang, 'hi-IN')
  assert.equal(speechSupported(synth, FakeUtterance), true)

  assert.deepEqual(
    speakSummary('hello', 'en', { synth: null, Utterance: null }),
    { ok: false, reason: 'unsupported' },
  )
  assert.equal(speechSupported(null, null), false)

  let cancelled = false
  stopSpeaking({ cancel: () => { cancelled = true } })
  assert.equal(cancelled, true)
})
