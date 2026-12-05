// Run with:  npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { resolveTheme } from './theme.js'

test('dark mode follows the choice, or the device when the choice is "system"', () => {
  assert.equal(resolveTheme('dark', false), true)
  assert.equal(resolveTheme('light', true), false)
  assert.equal(resolveTheme('system', true), true)
  assert.equal(resolveTheme('system', false), false)
  assert.equal(resolveTheme('rubbish', true), true) // unknown = follow the device
})
