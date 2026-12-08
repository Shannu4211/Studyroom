// The rules of the focus timer, as plain functions with no React in them.
// That makes them easy to test (see timer.test.js).
//
// The timer never counts seconds. Browsers slow background tabs down, so counting would drift.
// Instead it stores WHEN the phase ends (`endsAt`) and works out the time left from the clock.
// That is always right, even after the tab slept or the phone was locked.
//
// A timer state is a small object that can be saved in localStorage:
//   phase       'idle' | 'focus' | 'break'
//   running     true = counting down, false = paused (or idle)
//   plannedMs   length of this phase
//   endsAt      epoch ms when the phase ends (only while running)
//   remainingMs time left (only while paused)
//   startedAt   epoch ms when the focus session first started
//   topicId, topicName   what the user is studying (optional)
import { toISO } from './dates.js'

export const DEFAULT_SETTINGS = {
  focusMinutes: 25,
  breakMinutes: 5,
  sound: true, // beep when a phase ends
  notify: false, // browser notification when a phase ends
  ambient: 'off', // 'off' | 'rain' | 'brown' | 'white'
  ambientVolume: 0.3, // 0 to 1
}

export const LIMITS = { focus: { min: 1, max: 180 }, break: { min: 1, max: 60 } }
const AMBIENT_TYPES = ['off', 'rain', 'brown', 'white']

const clamp = (value, min, max, fallback) => {
  const n = Math.round(Number(value))
  return Number.isFinite(n) ? Math.min(max, Math.max(min, n)) : fallback
}

// Settings come from localStorage, so never trust them: fix anything odd.
export function normalizeSettings(raw) {
  const s = raw && typeof raw === 'object' ? raw : {}
  const volume = Number(s.ambientVolume)
  return {
    focusMinutes: clamp(s.focusMinutes, LIMITS.focus.min, LIMITS.focus.max, DEFAULT_SETTINGS.focusMinutes),
    breakMinutes: clamp(s.breakMinutes, LIMITS.break.min, LIMITS.break.max, DEFAULT_SETTINGS.breakMinutes),
    sound: typeof s.sound === 'boolean' ? s.sound : DEFAULT_SETTINGS.sound,
    notify: typeof s.notify === 'boolean' ? s.notify : DEFAULT_SETTINGS.notify,
    ambient: AMBIENT_TYPES.includes(s.ambient) ? s.ambient : DEFAULT_SETTINGS.ambient,
    ambientVolume: Number.isFinite(volume) ? Math.min(1, Math.max(0, volume)) : DEFAULT_SETTINGS.ambientVolume,
  }
}

export const IDLE = {
  phase: 'idle',
  running: false,
  plannedMs: 0,
  endsAt: null,
  remainingMs: 0,
  startedAt: null,
  topicId: null,
  topicName: null,
}

// Start a phase ('focus' or 'break') at time `now`.
export function startPhase(phase, minutes, now, topic = {}) {
  const plannedMs = minutes * 60000
  return {
    phase,
    running: true,
    plannedMs,
    endsAt: now + plannedMs,
    remainingMs: plannedMs,
    startedAt: now,
    topicId: topic.topicId ?? null,
    topicName: topic.topicName ?? null,
  }
}

// Milliseconds left in this phase.
export function remainingMs(state, now) {
  if (state.phase === 'idle') return 0
  return state.running ? Math.max(0, state.endsAt - now) : state.remainingMs
}

// 0 to 1: how much of the phase has passed (for the progress ring).
export function progress(state, now) {
  if (state.phase === 'idle' || state.plannedMs <= 0) return 0
  return Math.min(1, Math.max(0, (state.plannedMs - remainingMs(state, now)) / state.plannedMs))
}

export function isFinished(state, now) {
  return state.phase !== 'idle' && state.running && now >= state.endsAt
}

export function pause(state, now) {
  if (state.phase === 'idle' || !state.running) return state
  return { ...state, running: false, remainingMs: remainingMs(state, now), endsAt: null }
}

export function resume(state, now) {
  if (state.phase === 'idle' || state.running) return state
  return { ...state, running: true, endsAt: now + state.remainingMs }
}

// Milliseconds of FOCUS time done so far in the current session (pauses are not counted).
export function studiedMs(state, now) {
  if (state.phase !== 'focus') return 0
  return Math.max(0, state.plannedMs - remainingMs(state, now))
}

// Whole minutes studied so far. This is what "Stop" would save.
export function studiedMinutes(state, now) {
  return Math.floor(studiedMs(state, now) / 60000)
}

// Stop on purpose. A focus session that has run for at least 1 minute is kept, with the minutes really studied.
// Returns { state, session } where session is null when there is nothing to save.
export function stop(state, now) {
  let session = null
  if (state.phase === 'focus') {
    const minutes = studiedMinutes(state, now)
    if (minutes >= 1) session = { minutes, startedAt: state.startedAt, endedAt: now, topicId: state.topicId }
  }
  return { state: IDLE, session }
}

// Move on when time is up. Focus ends -> the session is finished and the break starts by itself.
// Break ends -> idle (the timer waits for the user).
//
// If the page was away for a long time (closed laptop, locked phone), several steps may have
// passed. We replay them using the planned end times, not "now", so the saved times are honest.
//
// Returns { state, sessions, ended } where `ended` = { phase, at } for the LAST phase that ended (or null).
export function advance(state, settings, now) {
  const sessions = []
  let ended = null
  let current = state
  while (isFinished(current, now)) {
    const at = current.endsAt
    ended = { phase: current.phase, at }
    if (current.phase === 'focus') {
      sessions.push({
        minutes: Math.round(current.plannedMs / 60000),
        startedAt: current.startedAt,
        endedAt: at,
        topicId: current.topicId,
      })
      current = startPhase('break', settings.breakMinutes, at, current)
    } else {
      current = IDLE
    }
  }
  return { state: current, sessions, ended }
}

// The body of POST /api/sessions. `date` is the user's own local day (the server runs on UTC).
export function toSessionPayload(session) {
  return {
    minutes: session.minutes,
    started_at: new Date(session.startedAt).toISOString(),
    ended_at: new Date(session.endedAt).toISOString(),
    date: toISO(new Date(session.startedAt)),
    topic_id: session.topicId || null,
  }
}

// A saved timer state comes from localStorage, so check it. Anything odd becomes "idle".
export function sanitizeState(raw) {
  if (!raw || typeof raw !== 'object') return IDLE
  if (raw.phase !== 'focus' && raw.phase !== 'break') return IDLE
  const num = (v) => typeof v === 'number' && Number.isFinite(v)
  if (!num(raw.plannedMs) || raw.plannedMs <= 0 || !num(raw.startedAt)) return IDLE
  if (raw.running ? !num(raw.endsAt) : !num(raw.remainingMs)) return IDLE
  return {
    phase: raw.phase,
    running: Boolean(raw.running),
    plannedMs: raw.plannedMs,
    endsAt: raw.running ? raw.endsAt : null,
    remainingMs: raw.running ? raw.plannedMs : Math.min(raw.remainingMs, raw.plannedMs),
    startedAt: raw.startedAt,
    topicId: typeof raw.topicId === 'string' ? raw.topicId : null,
    topicName: typeof raw.topicName === 'string' ? raw.topicName : null,
  }
}

// 1500000 -> "25:00". Rounds UP, so the clock shows 0:01 until the very end, never 0:00 too early.
export function formatClock(ms) {
  const totalSeconds = Math.ceil(Math.max(0, ms) / 1000)
  const minutes = Math.floor(totalSeconds / 60)
  const seconds = totalSeconds % 60
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
}

// 85 -> "1 h 25 min", 45 -> "45 min", 60 -> "1 h"
export function formatDuration(totalMinutes) {
  const m = Math.max(0, Math.round(totalMinutes))
  const hours = Math.floor(m / 60)
  const minutes = m % 60
  if (hours === 0) return `${minutes} min`
  return minutes === 0 ? `${hours} h` : `${hours} h ${minutes} min`
}

// Choices for the daily study goal (minutes; 0 = no goal). Same limits as the server: 15 to 720.
export const GOAL_OPTIONS = [0, 30, 60, 90, 120, 180, 240, 300, 360, 480, 600, 720]

// How far along today's goal is: { percent (0-100), done (goal reached?) }, or null when there is no goal.
export function goalProgress(todayMinutes, goalMinutes) {
  if (!goalMinutes) return null
  const percent = Math.min(100, Math.round((todayMinutes * 100) / goalMinutes))
  return { percent, done: todayMinutes >= goalMinutes }
}
