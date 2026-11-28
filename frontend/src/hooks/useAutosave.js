import { useCallback, useEffect, useRef, useState } from 'react'
import { errorMessage } from '../api/client'

// Autosave with a debounce.
//   queue({ title: 'New' })  -> remember the change and save it 1.5 s after the LAST change
//   queue(changes, { now: true }) -> save straight away (used for dropdowns and the pin button)
//   flush()   -> save now and wait. Returns true if everything is saved.
//   discard() -> forget unsaved changes (used before deleting the note)
//
// `save(changes)` must send the changes to the API. Keep its identity stable (useCallback).
export function useAutosave(save, delay = 1500) {
  // status: 'saved' | 'dirty' (waiting) | 'saving' | 'error'
  const [status, setStatus] = useState('saved')
  const [error, setError] = useState('')

  // useRef: a box that keeps a value between renders WITHOUT causing a re-render.
  // (Perfect for timers and for data the screen doesn't show.)
  const pending = useRef({}) // changes not saved yet
  const timer = useRef(null)
  const inFlight = useRef(null) // the save request that is running right now

  const flush = useCallback(async () => {
    clearTimeout(timer.current)
    // Never run two saves at once: wait for the running one first, so they can't arrive out of order.
    while (inFlight.current) await inFlight.current

    const changes = pending.current
    if (Object.keys(changes).length === 0) return true
    pending.current = {}
    setStatus('saving')

    const job = save(changes)
    inFlight.current = job.catch(() => {})
    try {
      await job
      setError('')
      setStatus(Object.keys(pending.current).length > 0 ? 'dirty' : 'saved')
    } catch (err) {
      // Put the changes back so the next save (or the Retry button) sends them again.
      pending.current = { ...changes, ...pending.current }
      setError(errorMessage(err))
      setStatus('error')
    } finally {
      inFlight.current = null
    }
    return Object.keys(pending.current).length === 0
  }, [save])

  const queue = useCallback(
    (changes, { now = false } = {}) => {
      pending.current = { ...pending.current, ...changes }
      setStatus('dirty')
      clearTimeout(timer.current)
      if (now) flush()
      else timer.current = setTimeout(flush, delay)
    },
    [flush, delay],
  )

  const discard = useCallback(() => {
    clearTimeout(timer.current)
    pending.current = {}
    setStatus('saved')
  }, [])

  // Leaving the page: save whatever is still waiting.
  useEffect(() => {
    return () => {
      flush()
    }
  }, [flush])

  // On a phone the user may switch apps or tabs: save as soon as the page is hidden.
  useEffect(() => {
    const onHide = () => {
      if (document.visibilityState === 'hidden') flush()
    }
    document.addEventListener('visibilitychange', onHide)
    return () => document.removeEventListener('visibilitychange', onHide)
  }, [flush])

  // Closing the tab with unsaved changes: ask the browser to show its "Leave site?" warning.
  useEffect(() => {
    if (status === 'saved') return
    const warn = (e) => {
      e.preventDefault()
      e.returnValue = ''
    }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [status])

  return { status, error, queue, flush, discard }
}
