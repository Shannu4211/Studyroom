import { useEffect, useState } from 'react'
import { errorMessage } from '../api/client'
import { sessionsApi } from '../api/study'
import { formatDuration } from '../utils/timer'
import { ErrorBox } from './AuthLayout'
import { EmptyState, ErrorState, LoadingState } from './StateViews'

const PAGE_SIZE = 20

// The newest study sessions, with a delete button for mistakes.
// Props: version (reload the list when this number changes), onChanged() (tell the parent a session was deleted)
export default function SessionList({ version, onChanged }) {
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [reloadKey, setReloadKey] = useState(0)

  // Load the first page now, and again whenever `version` changes (a new session was saved).
  useEffect(() => {
    let cancelled = false // ignore an answer that arrives after we already asked again
    setLoading(true)
    setError('')
    sessionsApi
      .list(0, PAGE_SIZE)
      .then((data) => {
        if (cancelled) return
        setItems(data.items)
        setTotal(data.total)
      })
      .catch((err) => !cancelled && setError(errorMessage(err)))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [version, reloadKey])

  async function loadMore() {
    setLoadingMore(true)
    setActionError('')
    try {
      const data = await sessionsApi.list(items.length, PAGE_SIZE)
      setItems((prev) => [...prev, ...data.items.filter((s) => !prev.some((p) => p.id === s.id))])
      setTotal(data.total)
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setLoadingMore(false)
    }
  }

  async function remove(session) {
    setActionError('')
    try {
      await sessionsApi.remove(session.id)
      setItems((prev) => prev.filter((s) => s.id !== session.id))
      setTotal((t) => t - 1)
      onChanged()
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  if (loading && items.length === 0) return <LoadingState text="Loading sessions…" />
  if (error) return <ErrorState message={error} onRetry={() => setReloadKey((k) => k + 1)} />
  if (items.length === 0) return <EmptyState title="No sessions yet" hint="Finish a focus session on the Timer tab and it shows up here." />

  return (
    <div>
      <ErrorBox message={actionError} />
      <ul className="divide-y divide-slate-100">
        {items.map((s) => (
          <li key={s.id} className="flex items-center gap-3 py-2.5">
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium">
                {formatDuration(s.minutes)}
                {(s.topic_name || s.subject_name) && (
                  <span className="font-normal text-slate-600">
                    {' · '}
                    {s.topic_name ?? s.subject_name}
                    {s.topic_name && s.subject_name && <span className="text-slate-400"> ({s.subject_name})</span>}
                  </span>
                )}
              </p>
              <p className="text-xs text-slate-500">
                {new Date(s.started_at).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })}
              </p>
            </div>
            <button
              onClick={() => remove(s)}
              aria-label={`Delete the ${formatDuration(s.minutes)} session`}
              className="rounded px-2 py-1 text-xs text-red-600 hover:bg-red-50"
            >
              ✕
            </button>
          </li>
        ))}
      </ul>
      {items.length < total && (
        <div className="pt-3 text-center">
          <button
            onClick={loadMore}
            disabled={loadingMore}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            {loadingMore ? 'Loading…' : `Load more (${total - items.length} left)`}
          </button>
        </div>
      )}
    </div>
  )
}
