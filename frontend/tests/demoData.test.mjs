import assert from 'node:assert/strict'
import test from 'node:test'
import { demoComparison, demoMarkets, demoSeries } from '../src/lib/demoData.js'

test('demo series returns history and requested forecast horizon', () => {
  const { history, forecast, last } = demoSeries('wheat', 'lucknow', 14)
  assert.equal(history.length, 60)
  assert.equal(forecast.length, 14)
  assert.equal(last, history.at(-1).price)
  assert.ok(forecast.every((p) => p.lower <= p.price && p.price <= p.upper))
})

test('demo markets and comparison are sample-labelled and ranked by net price', () => {
  assert.ok(demoMarkets('punjab').every((m) => m.name.includes('(sample)')))
  const rows = demoComparison('punjab', 'wheat', 2450)
  assert.ok(rows[0].netPrice >= rows.at(-1).netPrice)
})
