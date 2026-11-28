import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { errorMessage } from '../api/client'
import { currentAffairsApi } from '../api/currentAffairs'
import { ErrorBox } from '../components/AuthLayout'
import ConfirmDialog from '../components/ConfirmDialog'
import CurrentAffairCard from '../components/CurrentAffairCard'
import CurrentAffairForm from '../components/CurrentAffairForm'
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews'
import { useDebouncedValue } from '../hooks/useDebouncedValue'
import { CA_CATEGORIES, categoryInfo } from '../utils/categories'
import { addDays, formatDay, formatDayLong, todayISO } from '../utils/dates'

const PAGE_SIZE = 20
const PERIODS = [
  { value: 'all', label: 'All dates' },
  { value: 'today', label: 'Today' },
  { value: '7d', label: 'Last 7 days' },
  { value: '30d', label: 'Last 30 days' },
  { value: 'custom', label: 'Choose dates…' },
]

// Page: current affairs, newest news first, grouped by day.
export default function CurrentAffairs() {
  const [today] = useState(todayISO) // our own date: the server runs on UTC
  const [params, setParams] = useSearchParams()
  const category = params.get('category') || ''
  const tag = params.get('tag') || ''
  const topicId = params.get('topic_id') || ''

  const [search, setSearch] = useState('')
  const q = useDebouncedValue(search, 300)
  const [period, setPeriod] = useState('all')
  const [customFrom, setCustomFrom] = useState('')
  const [customTo, setCustomTo] = useState('')

  // Turn the chosen period into a date range for the server.
  const range = {
    all: {},
    today: { from: today, to: today },
    '7d': { from: addDays(today, -6), to: today },
    '30d': { from: addDays(today, -29), to: today },
    custom: { from: customFrom, to: customTo },
  }[period]
  const from = range.from || ''
  const to = range.to || ''

  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const [reloadKey, setReloadKey] = useState(0)

  const [adding, setAdding] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [toDelete, setToDelete] = useState(null)
  const [deleting, setDeleting] = useState(false)
  const [actionError, setActionError] = useState('')

  const filters = { q, category, tag, topic_id: topicId, from, to }
  const hasFilters = Boolean(q || category || tag || topicId || from || to)
  const badRange = from && to && from > to // "YYYY-MM-DD" strings compare like dates

  // Load the first page whenever a filter changes.
  useEffect(() => {
    if (badRange) return
    let cancelled = false
    setLoading(true)
    setError('')
    currentAffairsApi
      .list({ q, category, tag, topic_id: topicId, from, to, skip: 0, limit: PAGE_SIZE })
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
  }, [q, category, tag, topicId, from, to, badRange, reloadKey])

  function setFilter(key, value) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next, { replace: true })
  }

  function clearFilters() {
    setSearch('')
    setPeriod('all')
    setParams({}, { replace: true })
  }

  async function loadMore() {
    setLoadingMore(true)
    setActionError('')
    try {
      const data = await currentAffairsApi.list({ ...filters, skip: items.length, limit: PAGE_SIZE })
      setItems((prev) => [...prev, ...data.items.filter((e) => !prev.some((p) => p.id === e.id))])
      setTotal(data.total)
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setLoadingMore(false)
    }
  }

  async function create(data) {
    await currentAffairsApi.create(data) // if this fails, the form shows the error
    setReloadKey((k) => k + 1)
  }

  async function update(id, data) {
    await currentAffairsApi.update(id, data)
    setEditingId(null)
    setReloadKey((k) => k + 1) // the date may have changed, so reload to keep the order right
  }

  async function confirmDelete() {
    setDeleting(true)
    setActionError('')
    try {
      await currentAffairsApi.remove(toDelete.id)
      setItems((list) => list.filter((e) => e.id !== toDelete.id))
      setTotal((t) => t - 1)
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setToDelete(null)
      setDeleting(false)
    }
  }

  const groups = groupByDay(items)

  return (
    <div>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Current Affairs</h1>
          <p className="mt-1 text-sm text-slate-500">Short daily notes on the news, linked to your syllabus.</p>
        </div>
        {!adding && (
          <button onClick={() => setAdding(true)} className="shrink-0 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700">
            + Add entry
          </button>
        )}
      </div>

      {adding && (
        <div className="mt-6">
          <CurrentAffairForm onSave={create} onClose={() => setAdding(false)} />
        </div>
      )}

      {/* Search and filters */}
      <div className="mt-6 flex flex-col gap-2 sm:flex-row sm:flex-wrap">
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          maxLength={100}
          placeholder="Search headline, summary or tag…"
          aria-label="Search current affairs"
          className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 sm:min-w-60"
        />
        <select
          value={category}
          onChange={(e) => setFilter('category', e.target.value)}
          aria-label="Filter by category"
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500"
        >
          <option value="">All categories</option>
          {CA_CATEGORIES.map((c) => (
            <option key={c.value} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>
        <select
          value={period}
          onChange={(e) => setPeriod(e.target.value)}
          aria-label="Filter by date"
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500"
        >
          {PERIODS.map((p) => (
            <option key={p.value} value={p.value}>
              {p.label}
            </option>
          ))}
        </select>
      </div>

      {period === 'custom' && (
        <div className="mt-2 flex flex-wrap items-center gap-2 text-sm">
          <label className="flex items-center gap-2">
            From
            <input type="date" value={customFrom} onChange={(e) => setCustomFrom(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-3 py-1.5" />
          </label>
          <label className="flex items-center gap-2">
            To
            <input type="date" value={customTo} onChange={(e) => setCustomTo(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-3 py-1.5" />
          </label>
          {badRange && <span className="text-red-600">The first date must not be after the second.</span>}
        </div>
      )}

      {(tag || topicId || category) && (
        <div className="mt-3 flex flex-wrap gap-2 text-sm">
          {category && <FilterChip text={categoryInfo(category).label} onRemove={() => setFilter('category', '')} />}
          {tag && <FilterChip text={`#${tag}`} onRemove={() => setFilter('tag', '')} />}
          {topicId && <FilterChip text="One topic only" onRemove={() => setFilter('topic_id', '')} />}
        </div>
      )}

      <div className="mt-6 space-y-6">
        <ErrorBox message={actionError} />
        {loading && items.length === 0 && !badRange && <LoadingState text="Loading current affairs…" />}
        {!loading && error && <ErrorState message={error} onRetry={() => setReloadKey((k) => k + 1)} />}

        {!loading && !error && items.length === 0 &&
          (hasFilters ? (
            <div>
              <EmptyState title="No entries match" hint="Try a different search or date, or clear the filters." />
              <div className="mt-3 text-center">
                <button onClick={clearFilters} className="text-sm font-medium text-indigo-600 hover:underline">
                  Clear filters
                </button>
              </div>
            </div>
          ) : (
            <EmptyState title="No entries yet" hint='Click "Add entry" to write down today’s first news item.' />
          ))}

        {!error && items.length > 0 && (
          <div className={`space-y-6 transition-opacity ${loading ? 'opacity-50' : ''}`}>
            {groups.map(({ date, entries }) => (
              <section key={date}>
                <h2 className="mb-2 text-sm font-semibold uppercase tracking-wide text-slate-500">{dayHeading(date, today)}</h2>
                <div className="space-y-3">
                  {entries.map((entry) =>
                    editingId === entry.id ? (
                      <CurrentAffairForm key={entry.id} initial={entry} onSave={(data) => update(entry.id, data)} onClose={() => setEditingId(null)} />
                    ) : (
                      <CurrentAffairCard
                        key={entry.id}
                        entry={entry}
                        onEdit={() => setEditingId(entry.id)}
                        onDelete={() => setToDelete(entry)}
                        onTagClick={(t) => setFilter('tag', t)}
                        onCategoryClick={(c) => setFilter('category', c)}
                      />
                    ),
                  )}
                </div>
              </section>
            ))}
            {items.length < total && (
              <div className="text-center">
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
        )}
      </div>

      {toDelete && (
        <ConfirmDialog
          title={`Delete "${toDelete.title}"?`}
          message="You can't undo this."
          busy={deleting}
          onConfirm={confirmDelete}
          onCancel={() => setToDelete(null)}
        />
      )}
    </div>
  )
}

// The list is already newest-first, so entries of the same day sit together.
function groupByDay(entries) {
  const groups = []
  for (const entry of entries) {
    const last = groups[groups.length - 1]
    if (last && last.date === entry.date) last.entries.push(entry)
    else groups.push({ date: entry.date, entries: [entry] })
  }
  return groups
}

function dayHeading(date, today) {
  if (date === today) return 'Today'
  if (date === addDays(today, -1)) return 'Yesterday'
  return date.slice(0, 4) === today.slice(0, 4) ? formatDayLong(date) : formatDay(date)
}

function FilterChip({ text, onRemove }) {
  return (
    <span className="flex items-center gap-1.5 rounded-full bg-indigo-50 px-3 py-1 text-indigo-700">
      {text}
      <button onClick={onRemove} aria-label={`Remove filter ${text}`} className="text-indigo-400 hover:text-indigo-700">
        ✕
      </button>
    </span>
  )
}
