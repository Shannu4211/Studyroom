import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { errorMessage } from '../api/client'
import { resourcesApi } from '../api/resources'
import { syllabusApi } from '../api/syllabus'
import { ErrorBox } from '../components/AuthLayout'
import ConfirmDialog from '../components/ConfirmDialog'
import ResourceCard from '../components/ResourceCard'
import ResourceForm from '../components/ResourceForm'
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews'
import { useDebouncedValue } from '../hooks/useDebouncedValue'
import { useFetch } from '../hooks/useFetch'
import { RESOURCE_TYPES } from '../utils/categories'
import { groupByExam } from '../utils/subjects'

const PAGE_SIZE = 20

// Page: the resource library (links to PDFs, videos, websites and books).
export default function Resources() {
  // Filters that can be shared as a link live in the address bar (?type=video&tag=polity).
  const [params, setParams] = useSearchParams()
  const type = params.get('type') || ''
  const tag = params.get('tag') || ''
  const subjectId = params.get('subject_id') || ''
  const topicId = params.get('topic_id') || ''

  const [search, setSearch] = useState('')
  const q = useDebouncedValue(search, 300) // wait until the user stops typing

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

  const { data: subjects } = useFetch(syllabusApi.listAllSubjects) // for the subject filter only
  const filters = { q, type, tag, subject_id: subjectId, topic_id: topicId }
  const hasFilters = Boolean(q || type || tag || subjectId || topicId)

  // Load the first page whenever a filter changes.
  useEffect(() => {
    let cancelled = false // ignore answers that arrive after the filters changed again
    setLoading(true)
    setError('')
    resourcesApi
      .list({ q, type, tag, subject_id: subjectId, topic_id: topicId, skip: 0, limit: PAGE_SIZE })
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
  }, [q, type, tag, subjectId, topicId, reloadKey])

  function setFilter(key, value) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key === 'subject_id') next.delete('topic_id') // a new subject replaces a topic filter
    setParams(next, { replace: true })
  }

  function clearFilters() {
    setSearch('')
    setParams({}, { replace: true })
  }

  async function loadMore() {
    setLoadingMore(true)
    setActionError('')
    try {
      const data = await resourcesApi.list({ ...filters, skip: items.length, limit: PAGE_SIZE })
      setItems((prev) => [...prev, ...data.items.filter((r) => !prev.some((p) => p.id === r.id))])
      setTotal(data.total)
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setLoadingMore(false)
    }
  }

  async function create(data) {
    await resourcesApi.create(data) // if this fails, the form shows the error
    setAdding(false)
    setReloadKey((k) => k + 1) // the new one appears at the top
  }

  async function update(id, data) {
    const updated = await resourcesApi.update(id, data)
    setItems((list) => list.map((r) => (r.id === id ? updated : r)))
    setEditingId(null)
  }

  async function confirmDelete() {
    setDeleting(true)
    setActionError('')
    try {
      await resourcesApi.remove(toDelete.id)
      setItems((list) => list.filter((r) => r.id !== toDelete.id))
      setTotal((t) => t - 1)
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setToDelete(null)
      setDeleting(false)
    }
  }

  return (
    <div>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Resources</h1>
          <p className="mt-1 text-sm text-slate-500">Links to your PDFs, videos, websites and books, all in one place.</p>
        </div>
        {!adding && (
          <button onClick={() => setAdding(true)} className="shrink-0 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700">
            + Add resource
          </button>
        )}
      </div>

      {adding && (
        <div className="mt-6">
          <ResourceForm submitLabel="Add resource" onSave={create} onCancel={() => setAdding(false)} />
        </div>
      )}

      {/* Search and filters */}
      <div className="mt-6 flex flex-col gap-2 sm:flex-row">
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          maxLength={100}
          placeholder="Search by title, note or tag…"
          aria-label="Search resources"
          className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
        />
        {subjects?.length > 0 && (
          <select
            value={subjectId}
            onChange={(e) => setFilter('subject_id', e.target.value)}
            aria-label="Filter by subject"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500"
          >
            <option value="">All subjects</option>
            {groupByExam(subjects).map(([examName, list]) => (
              <optgroup key={examName} label={examName}>
                {list.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        )}
      </div>

      <div className="mt-3 flex flex-wrap gap-2 text-sm" role="group" aria-label="Filter by type">
        <TypeChip active={!type} onClick={() => setFilter('type', '')}>
          All
        </TypeChip>
        {RESOURCE_TYPES.map((t) => (
          <TypeChip key={t.value} active={type === t.value} onClick={() => setFilter('type', t.value)}>
            {t.icon} {t.label}
          </TypeChip>
        ))}
      </div>

      {(tag || topicId) && (
        <div className="mt-3 flex flex-wrap gap-2 text-sm">
          {tag && <FilterChip text={`#${tag}`} onRemove={() => setFilter('tag', '')} />}
          {topicId && <FilterChip text="One topic only" onRemove={() => setFilter('topic_id', '')} />}
        </div>
      )}

      <div className="mt-6 space-y-3">
        <ErrorBox message={actionError} />
        {loading && items.length === 0 && <LoadingState text="Loading your resources…" />}
        {!loading && error && <ErrorState message={error} onRetry={() => setReloadKey((k) => k + 1)} />}

        {!loading && !error && items.length === 0 &&
          (hasFilters ? (
            <div>
              <EmptyState title="No resources match" hint="Try a different search, or clear the filters." />
              <div className="mt-3 text-center">
                <button onClick={clearFilters} className="text-sm font-medium text-indigo-600 hover:underline">
                  Clear filters
                </button>
              </div>
            </div>
          ) : (
            <EmptyState title="No resources yet" hint='Click "Add resource" to save your first link, e.g. a YouTube lecture or a PDF on Google Drive.' />
          ))}

        {!error && items.length > 0 && (
          // While a new search is loading, keep the old results on screen but faded.
          <div className={`space-y-3 transition-opacity ${loading ? 'opacity-50' : ''}`}>
            {items.map((resource) =>
              editingId === resource.id ? (
                <ResourceForm
                  key={resource.id}
                  initial={resource}
                  submitLabel="Save"
                  onSave={(data) => update(resource.id, data)}
                  onCancel={() => setEditingId(null)}
                />
              ) : (
                <ResourceCard
                  key={resource.id}
                  resource={resource}
                  onEdit={() => setEditingId(resource.id)}
                  onDelete={() => setToDelete(resource)}
                  onTagClick={(t) => setFilter('tag', t)}
                />
              ),
            )}
            {items.length < total && (
              <div className="pt-2 text-center">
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
          message="Only the saved link is removed. The website or file itself is not touched."
          busy={deleting}
          onConfirm={confirmDelete}
          onCancel={() => setToDelete(null)}
        />
      )}
    </div>
  )
}

function TypeChip({ active, onClick, children }) {
  return (
    <button
      onClick={onClick}
      aria-pressed={active}
      className={`rounded-full px-3 py-1 ${active ? 'bg-indigo-600 text-white' : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50'}`}
    >
      {children}
    </button>
  )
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
