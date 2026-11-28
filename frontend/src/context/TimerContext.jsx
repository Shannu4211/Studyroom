import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { errorMessage } from '../api/client'
import { sessionsApi } from '../api/study'
import {
  notificationPermission,
  playBeep,
  requestNotifications,
  setAmbientVolume,
  showNotification,
  startAmbient,
  stopAmbient,
  unlockAudio,
} from '../utils/sound'
import {
  advance,
  formatClock,
  isFinished,
  normalizeSettings,
  pause,
  remainingMs,
  resume,
  sanitizeState,
  startPhase,
  stop,
  studiedMinutes,
  toSessionPayload,
} from '../utils/timer'
import { useAuth } from './AuthContext'

// The timer lives HERE, above all pages, so it keeps running while you move around the app.
// Rules of the timer are in utils/timer.js. This file connects them to React, the clock, the browser and the API.
const TimerContext = createContext(null)

// localStorage can be blocked (private mode) or full. The timer must still work, so never let it throw.
function readJSON(key, fallback) {
  try {
    const raw = localStorage.getItem(key)
    return raw ? JSON.parse(raw) : fallback
  } catch {
    return fallback
  }
}

function writeJSON(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value))
  } catch {
    // The timer still works. It just won't survive a page reload.
  }
}

// Finished sessions that are not saved on the server yet. They wait in localStorage,
// so a sleeping server or a lost connection never loses study time.
const isPayload = (p) =>
  p && typeof p === 'object' && Number.isFinite(p.minutes) && typeof p.started_at === 'string' && typeof p.ended_at === 'string' && typeof p.date === 'string'
const sameSession = (a, b) => a.started_at === b.started_at && a.ended_at === b.ended_at

function readPending(key) {
  const list = readJSON(key, [])
  return Array.isArray(list) ? list.filter(isPayload) : []
}

export function TimerProvider({ children }) {
  const { user } = useAuth()
  // Saved per user, so two people sharing one browser never mix up.
  const timerKey = `studyroom_timer_${user.id}`
  const settingsKey = `studyroom_timer_settings_${user.id}`
  const pendingKey = `studyroom_timer_pending_${user.id}`

  // useState keeps values the screen shows. Passing a function = "work this out once, on the first render".
  // Ambient sound always starts OFF after a reload: browsers block sound until the user clicks.
  const [settings, setSettings] = useState(() => ({ ...normalizeSettings(readJSON(settingsKey, null)), ambient: 'off' }))
  const [timer, setTimer] = useState(() => sanitizeState(readJSON(timerKey, null)))
  const [now, setNow] = useState(() => Date.now())
  const [pendingCount, setPendingCount] = useState(() => readPending(pendingKey).length)
  const [saveStatus, setSaveStatus] = useState('idle') // 'idle' | 'saving' | 'error'
  const [saveError, setSaveError] = useState('')
  const [savedVersion, setSavedVersion] = useState(0) // goes up every time a session reaches the server
  const [lastSaved, setLastSaved] = useState(null) // { minutes }, for a short "Saved" message

  // useRef: a box that keeps its value between renders WITHOUT causing a re-render.
  // The ticking code reads the newest timer and settings from here.
  const timerRef = useRef(timer)
  const settingsRef = useRef(settings)
  const savingRef = useRef(false)
  const baseTitle = useRef(document.title)

  // ----- changing the timer -----
  const commitTimer = useCallback(
    (next) => {
      timerRef.current = next
      setTimer(next)
      writeJSON(timerKey, next)
    },
    [timerKey],
  )

  // ----- saving sessions -----
  const writePending = useCallback(
    (list) => {
      writeJSON(pendingKey, list)
      setPendingCount(list.length)
    },
    [pendingKey],
  )

  const enqueue = useCallback(
    (payload) => {
      const list = readPending(pendingKey)
      if (!list.some((p) => sameSession(p, payload))) list.push(payload)
      writePending(list)
    },
    [pendingKey, writePending],
  )

  // Send waiting sessions to the server, one by one. Safe to call often: the server ignores a session it already has.
  const flushPending = useCallback(async () => {
    if (savingRef.current || readPending(pendingKey).length === 0) return
    savingRef.current = true
    setSaveStatus('saving')
    setSaveError('')
    try {
      for (;;) {
        const [item] = readPending(pendingKey)
        if (!item) break
        let saved = true
        try {
          await sessionsApi.create(item)
        } catch (err) {
          const status = err?.response?.status
          if (status === 404 && item.topic_id) {
            // The topic was deleted while the session was running. Keep the time, drop the topic, try again.
            writePending(readPending(pendingKey).map((p) => (sameSession(p, item) ? { ...p, topic_id: null } : p)))
            continue
          }
          // 4xx (except login / busy errors) = the server will never accept it. Drop it, so it can't block the rest.
          const neverWorks = status >= 400 && status < 500 && ![401, 408, 429].includes(status)
          if (!neverWorks) throw err // offline, server asleep, login expired...: keep it and try again later
          setSaveError(`One session could not be saved and was dropped: ${errorMessage(err)}`)
          saved = false
        }
        writePending(readPending(pendingKey).filter((p) => !sameSession(p, item)))
        if (saved) {
          setSavedVersion((v) => v + 1)
          setLastSaved({ minutes: item.minutes })
        }
      }
      setSaveStatus('idle')
    } catch (err) {
      setSaveStatus('error')
      setSaveError(errorMessage(err))
    } finally {
      savingRef.current = false
    }
  }, [pendingKey, writePending])

  // A phase ended: beep, and maybe a notification (only if you are looking at another tab).
  const announce = useCallback((phase) => {
    const s = settingsRef.current
    if (s.sound) playBeep()
    if (s.notify && document.hidden) {
      if (phase === 'focus') showNotification('Focus session done 🎉', `Take a ${s.breakMinutes}-minute break.`)
      else showNotification('Break is over', 'Ready for the next focus session?')
    }
  }, [])

  // ----- the clock -----
  // Runs twice a second while the timer is running, and when the tab comes back to the front.
  // It only READS the clock, so it is always right even if the browser slowed the tab down.
  const tick = useCallback(() => {
    const t = Date.now()
    setNow(t)
    const current = timerRef.current
    if (!isFinished(current, t)) return
    const { state, sessions, ended } = advance(current, settingsRef.current, t)
    commitTimer(state)
    if (sessions.length > 0) {
      sessions.forEach((s) => enqueue(toSessionPayload(s)))
      flushPending()
    }
    // Only beep if it ended just now, not when you come back hours later.
    if (ended && t - ended.at < 60000) announce(ended.phase)
  }, [commitTimer, enqueue, flushPending, announce])

  // useEffect: runs code after the page renders. The function it returns is the cleanup.
  useEffect(() => {
    if (!timer.running) return
    const id = setInterval(tick, 500)
    return () => clearInterval(id)
  }, [timer.running, tick])

  // On start (a reload, or the browser woke up): catch up, and send sessions that are still waiting.
  useEffect(() => {
    tick()
    flushPending()
  }, [tick, flushPending])

  // Coming back to the tab, or the internet coming back: catch up and retry saving.
  useEffect(() => {
    const onVisible = () => {
      if (document.visibilityState === 'visible') {
        tick()
        flushPending()
      }
    }
    document.addEventListener('visibilitychange', onVisible)
    window.addEventListener('online', flushPending)
    return () => {
      document.removeEventListener('visibilitychange', onVisible)
      window.removeEventListener('online', flushPending)
    }
  }, [tick, flushPending])

  // While sessions are waiting, retry every minute.
  useEffect(() => {
    if (pendingCount === 0) return
    const id = setInterval(flushPending, 60000)
    return () => clearInterval(id)
  }, [pendingCount, flushPending])

  // Another tab of the app changed the timer: follow it.
  useEffect(() => {
    const onStorage = (e) => {
      if (e.key === timerKey) {
        let next = null
        try {
          next = e.newValue ? JSON.parse(e.newValue) : null
        } catch {
          // ignore: becomes idle
        }
        next = sanitizeState(next)
        timerRef.current = next
        setTimer(next)
        setNow(Date.now())
      } else if (e.key === pendingKey) {
        setPendingCount(readPending(pendingKey).length)
      }
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [timerKey, pendingKey])

  // The countdown in the browser tab's title, so you see it from other tabs.
  const remaining = remainingMs(timer, now)
  const clockText = formatClock(remaining)
  useEffect(() => {
    if (timer.phase === 'idle') {
      document.title = baseTitle.current
      return
    }
    const label = timer.phase === 'focus' ? 'Focus' : 'Break'
    document.title = `${clockText} · ${label}${timer.running ? '' : ' (paused)'} — ${baseTitle.current}`
  }, [timer.phase, timer.running, clockText])
  useEffect(() => {
    const title = baseTitle.current
    return () => {
      document.title = title // on logout
    }
  }, [])

  // ----- ambient sound -----
  useEffect(() => {
    if (settings.ambient === 'off') stopAmbient()
    else startAmbient(settings.ambient, settingsRef.current.ambientVolume)
  }, [settings.ambient])
  useEffect(() => {
    setAmbientVolume(settings.ambientVolume)
  }, [settings.ambientVolume])
  useEffect(() => stopAmbient, []) // stop the sound on logout

  // ----- what the buttons do -----
  const updateSettings = useCallback(
    (partial) => {
      const next = normalizeSettings({ ...settingsRef.current, ...partial })
      settingsRef.current = next
      setSettings(next)
      writeJSON(settingsKey, next)
    },
    [settingsKey],
  )

  const startFocus = useCallback(
    (topic = {}) => {
      unlockAudio() // we are inside a click, so the browser allows sound from now on (the end beep needs this)
      const t = Date.now()
      commitTimer(startPhase('focus', settingsRef.current.focusMinutes, t, topic))
      setNow(t)
    },
    [commitTimer],
  )

  const pauseTimer = useCallback(() => {
    const t = Date.now()
    commitTimer(pause(timerRef.current, t))
    setNow(t)
  }, [commitTimer])

  const resumeTimer = useCallback(() => {
    const t = Date.now()
    commitTimer(resume(timerRef.current, t))
    setNow(t)
  }, [commitTimer])

  // Stop on purpose (also "skip break"). A focus session of at least 1 minute is saved.
  const stopTimer = useCallback(() => {
    const t = Date.now()
    const { state, session } = stop(timerRef.current, t)
    commitTimer(state)
    setNow(t)
    if (session) {
      enqueue(toSessionPayload(session))
      flushPending()
    }
  }, [commitTimer, enqueue, flushPending])

  const setAmbient = useCallback(
    (type) => {
      unlockAudio() // must happen inside the click
      updateSettings({ ambient: type })
    },
    [updateSettings],
  )

  // Ask the browser for permission. Returns true if notifications are allowed.
  const enableNotifications = useCallback(async () => {
    const permission = notificationPermission() === 'granted' ? 'granted' : await requestNotifications()
    const allowed = permission === 'granted'
    updateSettings({ notify: allowed })
    return allowed
  }, [updateSettings])

  const value = {
    timer,
    now,
    remaining,
    clockText,
    studied: studiedMinutes(timer, now), // whole minutes studied in the current focus session
    settings,
    updateSettings,
    startFocus,
    pauseTimer,
    resumeTimer,
    stopTimer,
    setAmbient,
    enableNotifications,
    pendingCount,
    saveStatus,
    saveError,
    retrySave: flushPending,
    savedVersion,
    lastSaved,
  }

  return <TimerContext.Provider value={value}>{children}</TimerContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export const useTimer = () => useContext(TimerContext)
