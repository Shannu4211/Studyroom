import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { errorMessage } from '../api/client'
import { notesApi } from '../api/notes'
import { syllabusApi } from '../api/syllabus'
import { ErrorBox } from '../components/AuthLayout'
import NoteCard from '../components/NoteCard'
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews'
import { useDebouncedValue } from '../hooks/useDebouncedValue'
import { useFetch } from '../hooks/useFetch'
import { groupByExam } from '../utils/subjects'

const PAGE_SIZE = 20

// Page: all notes, with search and filters. Pinned notes come first.
export default function Notes() {
  const navigate = useNavigate()

  // Filters that can be shared as links (e.g. the "📝 2" badge on a topic) live in the URL.
  const [params, setParams] = useSearchParams()
  const subjectId = params.get('subject_id') || ''
  const topicId = params.get('topic_id') || ''
  const tag = params.get('tag') || ''

  const [search, setSearch] = useState('')
  const q = useDebouncedValue(search, 300) // wait until the user stops typing

  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [creating, setCreating] = useState(false)
  const [reloadKey, setReloadKey] = useState(0) // change it to reload the list

  // Subjects are only used for the filter dropdown and the subject label on each card.
  // If loading them fails the page still works, so we ignore that error.
  const { data: subjects } = useFetch(syllabusApi.listAllSubjects)
  const subjectName = (id) => subjects?.find((s) => s.id === id)?.name ?? ''

  const filters = { q, tag, subject_id: subjectId, topic_id: topicId }
  const hasFilters = Boolean(q || tag || subjectId || topicId)

  // Load the first page whenever a filter changes.
  useEffect(() => {
    let cancelled = false // ignore answers that arrive after the filters changed again
    setLoading(true)
    setError('')
    notesApi
      .list({ q, tag, subject_id: subjectId, topic_id: topicId, skip: 0, limit: PAGE_SIZE })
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
  }, [q, tag, subjectId, topicId, reloadKey])

  function setFilter(key, value) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    // Picking a subject replaces any topic filter.
    if (key === 'subject_id') next.delete('topic_id')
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
      const data = await notesApi.list({ ...filters, skip: items.length, limit: PAGE_SIZE })
      // Skip any note we already have (in case something changed between pages).
      setItems((prev) => [...prev, ...data.items.filter((n) => !prev.some((p) => p.id === n.id))])
      setTotal(data.total)
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setLoadingMore(false)
    }
  }

  async function togglePin(note) {
    setActionError('')
    try {
      await notesApi.update(note.id, { pinned: !note.pinned })
      setReloadKey((k) => k + 1) // reload, so the note moves to its new place
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  async function newNote() {
    setCreating(true)
    setActionError('')
    try {
      // If you are looking at one topic (or subject), the new note is linked to it.
      const note = await notesApi.create({
        title: 'Untitled',
        topic_id: topicId || null,
        subject_id: topicId ? null : subjectId || null,
      })
      navigate(`/notes/${note.id}`)
    } catch (err) {
      setActionError(errorMessage(err))
      setCreating(false)
    }
  }

  return (
    <div>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Notes</h1>
          <p className="mt-1 text-sm text-slate-500">Everything you write while you study.</p>
        </div>
        <button
          onClick={newNote}
          disabled={creating}
          className="shrink-0 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
        >
          {creating ? 'Creating…' : '+ New note'}
        </button>
      </div>

      {/* Search and filters */}
      <div className="mt-6 flex flex-col gap-2 sm:flex-row">
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          maxLength={100}
          placeholder="Search by title or tag…"
          aria-label="Search notes"
          className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
        />
        {subjects && subjects.length > 0 && (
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

      {(tag || topicId) && (
        <div className="mt-3 flex flex-wrap gap-2 text-sm">
          {tag && <FilterChip text={`#${tag}`} onRemove={() => setFilter('tag', '')} />}
          {topicId && <FilterChip text="One topic only" onRemove={() => setFilter('topic_id', '')} />}
        </div>
      )}

      <div className="mt-6 space-y-3">
        <ErrorBox message={actionError} />

        {loading && items.length === 0 && <LoadingState text="Loading your notes…" />}
        {!loading && error && <ErrorState message={error} onRetry={() => setReloadKey((k) => k + 1)} />}

        {!loading && !error && items.length === 0 && (
          hasFilters ? (
            <div>
              <EmptyState title="No notes match" hint="Try a different search, or clear the filters." />
              <div className="mt-3 text-center">
                <button onClick={clearFilters} className="text-sm font-medium text-indigo-600 hover:underline">
                  Clear filters
                </button>
              </div>
            </div>
          ) : (
            <EmptyState title="No notes yet" hint='Click "New note" to write your first one.' />
          )
        )}

        {!error && items.length > 0 && (
          // While a new search is loading, keep the old results on screen but faded.
          <div className={`space-y-3 transition-opacity ${loading ? 'opacity-50' : ''}`}>
            {items.map((note) => (
              <NoteCard
                key={note.id}
                note={note}
                subjectName={subjectName(note.subject_id)}
                onTogglePin={() => togglePin(note)}
                onTagClick={(t) => setFilter('tag', t)}
              />
            ))}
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
    </div>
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
