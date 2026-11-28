// Run with:  npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { createServerStatus, isSessionExpired, RETRY_DELAYS, retryDelay, shouldRetry } from './retry.js'

const err = (method, status, extra = {}) => ({
  config: { method, url: '/api/notes' },
  response: status ? { status } : undefined,
  ...extra,
})

test('reads are retried when the server is asleep or not ready', () => {
  assert.equal(shouldRetry(err('get', undefined), 0), true) // no answer at all
  assert.equal(shouldRetry(err('get', 503), 0), true)
  assert.equal(shouldRetry(err('GET', 502), 3), true)
})

test('saves are never retried automatically, and normal errors are not retried', () => {
  for (const method of ['post', 'patch', 'delete']) assert.equal(shouldRetry(err(method, undefined), 0), false)
  assert.equal(shouldRetry(err('get', 404), 0), false)
  assert.equal(shouldRetry(err('get', 401), 0), false)
  assert.equal(shouldRetry(err('get', 500), 0), false) // a real bug: retrying won't help
  assert.equal(shouldRetry(err('get', undefined, { code: 'ERR_CANCELED' }), 0), false)
  assert.equal(shouldRetry({}, 0), false)
})

test('retries stop after about a minute', () => {
  assert.equal(shouldRetry(err('get', undefined), RETRY_DELAYS.length), false)
  const total = RETRY_DELAYS.reduce((a, b) => a + b, 0)
  assert.ok(total >= 55000 && total <= 65000)
  assert.equal(retryDelay(0), 1000)
  assert.equal(retryDelay(99), 15000)
})

test('an expired login is noticed, but a wrong password is not', () => {
  const expired = { config: { url: '/api/tasks' }, response: { status: 401 } }
  assert.equal(isSessionExpired(expired, true), true)
  assert.equal(isSessionExpired(expired, false), false) // no token was sent
  assert.equal(isSessionExpired({ config: { url: '/api/auth/login' }, response: { status: 401 } }, true), false)
  assert.equal(isSessionExpired({ config: { url: '/api/tasks' }, response: { status: 403 } }, true), false)
})

test('the waking-up status follows slow and waiting requests', () => {
  const s = createServerStatus()
  let calls = 0
  const stop = s.subscribe(() => (calls += 1))
  assert.equal(s.isWaking(), false)
  s.slowStarted()
  assert.equal(s.isWaking(), true)
  s.retryWaitStarted()
  s.slowEnded()
  assert.equal(s.isWaking(), true) // still waiting for a retry
  s.retryWaitEnded()
  assert.equal(s.isWaking(), false)
  s.slowEnded() // never below zero
  assert.equal(s.isWaking(), false)
  stop()
  s.slowStarted()
  assert.equal(calls, 5) // no more calls after unsubscribing
})
