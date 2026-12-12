// Run with:  npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { READINESS_PARTS, readinessLevel } from './readiness.js'

test('readiness levels', () => {
  assert.equal(readinessLevel(null), null)
  assert.equal(readinessLevel(undefined), null)
  assert.equal(readinessLevel(0).label, 'Early days')
  assert.equal(readinessLevel(39).label, 'Early days')
  assert.equal(readinessLevel(40).label, 'Getting there')
  assert.equal(readinessLevel(69).label, 'Getting there')
  assert.equal(readinessLevel(70).label, 'On track')
  assert.equal(readinessLevel(100).label, 'On track')
})

test('the parts add up to 100, like the server weights', () => {
  assert.equal(READINESS_PARTS.reduce((sum, p) => sum + p.weight, 0), 100)
})
