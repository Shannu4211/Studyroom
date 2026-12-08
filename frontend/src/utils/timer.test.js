// Run with:  npm test   (uses Node's built-in test runner, no extra packages)
import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  advance,
  DEFAULT_SETTINGS,
  formatClock,
  formatDuration,
  goalProgress,
  GOAL_OPTIONS,
  IDLE,
  isFinished,
  normalizeSettings,
  pause,
  progress,
  remainingMs,
  resume,
  sanitizeState,
  startPhase,
  stop,
  studiedMinutes,
  toSessionPayload,
} from './timer.js'

const MIN = 60000
const T0 = new Date(2027, 2, 10, 9, 0, 0).getTime() // 10 March 2027, 9:00 in the machine's own time zone
const settings = { ...DEFAULT_SETTINGS, focusMinutes: 25, breakMinutes: 5 }

test('a new focus phase counts down from the planned time', () => {
  const s = startPhase('focus', 25, T0, { topicId: 'abc', topicName: 'Preamble' })
  assert.equal(s.phase, 'focus')
  assert.equal(s.running, true)
  assert.equal(s.endsAt, T0 + 25 * MIN)
  assert.equal(remainingMs(s, T0), 25 * MIN)
  assert.equal(remainingMs(s, T0 + 10 * MIN), 15 * MIN)
  assert.equal(remainingMs(s, T0 + 99 * MIN), 0) // never negative
  assert.equal(s.topicId, 'abc')
  assert.equal(s.topicName, 'Preamble')
  assert.equal(progress(s, T0 + 5 * MIN), 0.2)
})

test('idle has nothing left and is never finished', () => {
  assert.equal(remainingMs(IDLE, T0), 0)
  assert.equal(isFinished(IDLE, T0 + 1e9), false)
  assert.equal(progress(IDLE, T0), 0)
})

test('a phase is finished exactly when its end time is reached', () => {
  const s = startPhase('focus', 25, T0)
  assert.equal(isFinished(s, T0 + 25 * MIN - 1), false)
  assert.equal(isFinished(s, T0 + 25 * MIN), true)
})

test('pausing freezes the time and resuming continues from the same point', () => {
  const s = startPhase('focus', 25, T0)
  const paused = pause(s, T0 + 10 * MIN)
  assert.equal(paused.running, false)
  assert.equal(paused.endsAt, null)
  assert.equal(remainingMs(paused, T0 + 10 * MIN), 15 * MIN)
  assert.equal(remainingMs(paused, T0 + 500 * MIN), 15 * MIN) // time passing does nothing while paused
  assert.equal(isFinished(paused, T0 + 500 * MIN), false)

  const resumed = resume(paused, T0 + 30 * MIN) // paused for 20 minutes
  assert.equal(resumed.running, true)
  assert.equal(resumed.endsAt, T0 + 45 * MIN)
  assert.equal(resumed.startedAt, T0) // the session still started at T0
  assert.equal(remainingMs(resumed, T0 + 30 * MIN), 15 * MIN)
})

test('pause and resume ignore states they do not apply to', () => {
  assert.equal(pause(IDLE, T0), IDLE)
  assert.equal(resume(IDLE, T0), IDLE)
  const running = startPhase('focus', 25, T0)
  assert.equal(resume(running, T0 + MIN), running) // already running
  const paused = pause(running, T0 + MIN)
  assert.equal(pause(paused, T0 + 2 * MIN), paused) // already paused
})

test('when focus ends, the session is saved and the break starts by itself', () => {
  const s = startPhase('focus', 25, T0, { topicId: 'abc' })
  const { state, sessions, ended } = advance(s, settings, T0 + 25 * MIN + 2000)
  assert.deepEqual(sessions, [{ minutes: 25, startedAt: T0, endedAt: T0 + 25 * MIN, topicId: 'abc' }])
  assert.equal(state.phase, 'break')
  assert.equal(state.running, true)
  assert.equal(state.startedAt, T0 + 25 * MIN) // the break begins when focus ended, not when we noticed
  assert.equal(remainingMs(state, T0 + 25 * MIN + 2000), 5 * MIN - 2000)
  assert.deepEqual(ended, { phase: 'focus', at: T0 + 25 * MIN })
})

test('when the break ends the timer goes idle and saves nothing', () => {
  const s = startPhase('break', 5, T0)
  const { state, sessions, ended } = advance(s, settings, T0 + 5 * MIN)
  assert.equal(state.phase, 'idle')
  assert.deepEqual(sessions, [])
  assert.deepEqual(ended, { phase: 'break', at: T0 + 5 * MIN })
})

test('nothing happens before the time is up', () => {
  const s = startPhase('focus', 25, T0)
  const result = advance(s, settings, T0 + 24 * MIN)
  assert.equal(result.state, s)
  assert.deepEqual(result.sessions, [])
  assert.equal(result.ended, null)
})

test('if the page was away for hours, one session is saved with its real end time, then idle', () => {
  const s = startPhase('focus', 25, T0)
  const { state, sessions } = advance(s, settings, T0 + 6 * 60 * MIN) // came back 6 hours later
  assert.equal(sessions.length, 1)
  assert.equal(sessions[0].endedAt, T0 + 25 * MIN) // not "6 hours later"
  assert.equal(state.phase, 'idle') // the break is long over as well
})

test('coming back in the middle of the break keeps the break running', () => {
  const s = startPhase('focus', 25, T0)
  const { state, sessions } = advance(s, settings, T0 + 27 * MIN)
  assert.equal(sessions.length, 1)
  assert.equal(state.phase, 'break')
  assert.equal(remainingMs(state, T0 + 27 * MIN), 3 * MIN)
})

test('a paused session does not finish by itself', () => {
  const paused = pause(startPhase('focus', 25, T0), T0 + 10 * MIN)
  const result = advance(paused, settings, T0 + 999 * MIN)
  assert.equal(result.state, paused)
  assert.deepEqual(result.sessions, [])
})

test('a session with a pause keeps its minutes and a longer start-to-end time', () => {
  let s = startPhase('focus', 25, T0)
  s = pause(s, T0 + 10 * MIN)
  s = resume(s, T0 + 30 * MIN)
  const { sessions } = advance(s, settings, T0 + 60 * MIN)
  assert.equal(sessions[0].minutes, 25)
  assert.equal(sessions[0].endedAt - sessions[0].startedAt, 45 * MIN) // 25 minutes of focus + 20 of pause
})

test('stopping early keeps only the whole minutes really studied', () => {
  const s = startPhase('focus', 25, T0, { topicId: 'abc' })
  assert.equal(studiedMinutes(s, T0 + 10.9 * MIN), 10)
  const { state, session } = stop(s, T0 + 10.9 * MIN)
  assert.equal(state, IDLE)
  assert.deepEqual(session, { minutes: 10, startedAt: T0, endedAt: T0 + 10.9 * MIN, topicId: 'abc' })
})

test('stopping before one minute saves nothing', () => {
  const { session } = stop(startPhase('focus', 25, T0), T0 + 59000)
  assert.equal(session, null)
})

test('pauses are not counted as studied time when stopping', () => {
  let s = startPhase('focus', 25, T0)
  s = pause(s, T0 + 10 * MIN)
  s = resume(s, T0 + 40 * MIN) // 30 minutes of pause
  const { session } = stop(s, T0 + 45 * MIN) // 5 more minutes of focus
  assert.equal(session.minutes, 15)
})

test('stopping while paused counts the time before the pause', () => {
  const s = pause(startPhase('focus', 25, T0), T0 + 12 * MIN)
  assert.equal(stop(s, T0 + 999 * MIN).session.minutes, 12)
})

test('stopping a break (or skipping it) never saves a session', () => {
  const { state, session } = stop(startPhase('break', 5, T0), T0 + 2 * MIN)
  assert.equal(state, IDLE)
  assert.equal(session, null)
})

test('the saved session has the shape the server expects, with the local day of the start', () => {
  const late = new Date(2027, 2, 10, 23, 50).getTime() // 10 March, 23:50 local time
  const payload = toSessionPayload({ minutes: 25, startedAt: late, endedAt: late + 25 * MIN, topicId: 'abc' })
  assert.equal(payload.minutes, 25)
  assert.equal(payload.date, '2027-03-10') // the day the user started, in the user's own time zone
  assert.equal(payload.topic_id, 'abc')
  assert.equal(payload.started_at, new Date(late).toISOString())
  assert.equal(payload.ended_at, new Date(late + 25 * MIN).toISOString())
  assert.equal(toSessionPayload({ minutes: 1, startedAt: late, endedAt: late + MIN, topicId: null }).topic_id, null)
})

test('a saved timer state is checked before it is used', () => {
  const good = startPhase('focus', 25, T0, { topicId: 'abc', topicName: 'Preamble' })
  assert.deepEqual(sanitizeState(JSON.parse(JSON.stringify(good))), good)
  const paused = pause(good, T0 + 5 * MIN)
  assert.deepEqual(sanitizeState(JSON.parse(JSON.stringify(paused))), paused)

  for (const bad of [null, undefined, 'x', 42, [], {}, { phase: 'sleeping' }, { ...good, plannedMs: -1 }, { ...good, endsAt: 'soon' }, { ...good, startedAt: null }]) {
    assert.equal(sanitizeState(bad), IDLE)
  }
  assert.equal(sanitizeState({ ...paused, remainingMs: undefined }), IDLE)
  assert.equal(sanitizeState({ ...paused, remainingMs: 999 * MIN }).remainingMs, 25 * MIN) // never more than planned
})

test('settings are fixed when they are odd', () => {
  assert.deepEqual(normalizeSettings(undefined), DEFAULT_SETTINGS)
  assert.deepEqual(normalizeSettings('rubbish'), DEFAULT_SETTINGS)
  const s = normalizeSettings({ focusMinutes: 500, breakMinutes: 0, sound: 'yes', ambient: 'thunder', ambientVolume: 7 })
  assert.equal(s.focusMinutes, 180) // the largest allowed
  assert.equal(s.breakMinutes, 1) // the smallest allowed
  assert.equal(s.sound, true) // not a boolean: back to the default
  assert.equal(s.ambient, 'off')
  assert.equal(s.ambientVolume, 1)
  assert.equal(normalizeSettings({ focusMinutes: '50', breakMinutes: 7.4 }).focusMinutes, 50)
  assert.equal(normalizeSettings({ focusMinutes: 'abc' }).focusMinutes, 25)
  assert.equal(normalizeSettings({ focusMinutes: 45, ambient: 'rain', notify: true }).ambient, 'rain')
})

test('the clock text rounds up, so it only shows 00:00 when time is really up', () => {
  assert.equal(formatClock(25 * MIN), '25:00')
  assert.equal(formatClock(25 * MIN - 1), '25:00')
  assert.equal(formatClock(61 * 1000), '01:01')
  assert.equal(formatClock(1), '00:01')
  assert.equal(formatClock(0), '00:00')
  assert.equal(formatClock(-5000), '00:00')
  assert.equal(formatClock(180 * MIN), '180:00')
})

test('durations are easy to read', () => {
  assert.equal(formatDuration(0), '0 min')
  assert.equal(formatDuration(45), '45 min')
  assert.equal(formatDuration(60), '1 h')
  assert.equal(formatDuration(85), '1 h 25 min')
  assert.equal(formatDuration(600), '10 h')
})

test('daily goal progress', () => {
  assert.equal(goalProgress(30, 0), null) // no goal
  assert.deepEqual(goalProgress(30, 120), { percent: 25, done: false })
  assert.deepEqual(goalProgress(120, 120), { percent: 100, done: true })
  assert.deepEqual(goalProgress(200, 120), { percent: 100, done: true }) // never above 100
  assert.ok(GOAL_OPTIONS.every((m) => m === 0 || (m >= 15 && m <= 720))) // same limits as the server
})
