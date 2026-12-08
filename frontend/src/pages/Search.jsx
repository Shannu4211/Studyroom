import { useCallback } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import api from '../api/client'
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews'
import { useFetch } from '../hooks/useFetch'
import { formatShort } from '../utils/dates'

// Page: results for the search box at the top of the sidebar (/search?q=...).
const GROUPS = [
  { key: 'topics', label: 'Syllabus topics', icon: '📚', link: (h) => `/syllabus/${h.exam_id}` },
  { key: 'notes', label: 'Notes', icon: '📝', link: (h) => `/notes/${h.id}` },
  { key: 'resources', label: 'Resources', icon: '🔗', link: () => '/resources', external: (h) => h.url },
  { key: 'current_affairs', label: 'Current affairs', icon: '📰', link: () => '/current-affairs' },
  { key: 'tasks', label: 'Planner tasks', icon: '🗓️', link: (h) => `/planner?date=${h.date}` },
  { key: 'mock_tests', label: 'Mock tests', icon: '🎯', link: () => '/mock-tests' },
]

export default function Search() {
  const [params] = useSearchParams()
  const q = (params.get('q') || '').trim()
  const fetcher = useCallback(
    () => (q.length >= 2 ? api.get('/api/search', { params: { q } }).then((r) => r.data) : Promise.resolve(null)),
    [q],
  )
  const { data, loading, error, reload } = useFetch(fetcher)

  return (
    <div>
      <h1 className="text-2xl font-semibold">Search</h1>
      <p className="mt-1 text-sm text-slate-500">{q ? <>Results for “{q}”</> : 'Type in the search box in the menu.'}</p>

      <div className="mt-6 space-y-4">
        {q.length > 0 && q.length < 2 && <EmptyState title="Type at least 2 characters" />}
        {loading && q.length >= 2 && <LoadingState text="Searching…" />}
        {!loading && error && <ErrorState message={error} onRetry={reload} />}
        {!loading && !error && data && data.total === 0 && <EmptyState title="Nothing found" hint="Try another word, or part of a word." />}

        {!loading && !error && data && data.total > 0 &&
          GROUPS.filter((g) => data[g.key].length > 0).map((g) => (
            <section key={g.key} className="rounded-2xl border border-slate-200 bg-white p-4">
              <h2 className="text-sm font-semibold text-slate-600">
                {g.icon} {g.label}
              </h2>
              <ul className="mt-2 divide-y divide-slate-100">
                {data[g.key].map((hit) => (
                  <li key={hit.id} className="py-2">
                    {g.external?.(hit) ? (
                      <a href={g.external(hit)} target="_blank" rel="noopener noreferrer" className="font-medium hover:text-indigo-700 hover:underline">
                        {hit.title} ↗
                      </a>
                    ) : (
                      <Link to={g.link(hit)} className="font-medium hover:text-indigo-700 hover:underline">
                        {hit.title}
                      </Link>
                    )}
                    {(hit.detail || hit.date) && (
                      <p className="wrap-break-word text-xs text-slate-500">
                        {[hit.date && formatShort(hit.date), hit.detail].filter(Boolean).join(' · ')}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          ))}
      </div>
    </div>
  )
}
