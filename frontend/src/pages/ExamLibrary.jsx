import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { catalogApi } from '../api/catalog'
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews'
import { useFetch } from '../hooks/useFetch'

// Page: the exam library. Browse ready-made syllabi and open one to see it and add it.
export default function ExamLibrary() {
  const { data: exams, loading, error, reload } = useFetch(catalogApi.list)
  const [category, setCategory] = useState('') // '' = all categories
  const [query, setQuery] = useState('')

  // The category chips, in the order they first appear in the list.
  // useMemo: only recalculated when `exams` changes, not on every keystroke in the search box.
  const categories = useMemo(() => {
    const seen = new Map()
    for (const e of exams ?? []) seen.set(e.category, e.category_label)
    return [...seen]
  }, [exams])

  const q = query.trim().toLowerCase()
  const shown = (exams ?? []).filter(
    (e) =>
      (!category || e.category === category) &&
      (!q || `${e.name} ${e.short_name} ${e.conducting_body}`.toLowerCase().includes(q)),
  )

  return (
    <div>
      <Link to="/syllabus" className="text-sm text-indigo-600 hover:underline">
        ← My exams
      </Link>
      <h1 className="mt-2 text-2xl font-semibold">Exam library</h1>
      <p className="mt-1 text-sm text-slate-500">
        Ready-made syllabi of central government exams. Add one to your exams and start ticking off topics.
      </p>

      {!loading && !error && exams?.length > 0 && (
        <div className="mt-5 space-y-3">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search, e.g. CGL, UPSC, Railway"
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          />
          <div className="flex flex-wrap gap-2">
            <Chip active={!category} onClick={() => setCategory('')}>
              All
            </Chip>
            {categories.map(([value, label]) => (
              <Chip key={value} active={category === value} onClick={() => setCategory(value)}>
                {label}
              </Chip>
            ))}
          </div>
        </div>
      )}

      <div className="mt-5 space-y-3">
        {loading && <LoadingState text="Loading the exam library…" />}
        {!loading && error && <ErrorState message={error} onRetry={reload} />}
        {!loading && !error && shown.length === 0 && (
          <EmptyState title="No exams match" hint="Try another search or category." />
        )}
        {!loading && !error && (
          <div className="grid gap-3 sm:grid-cols-2">
            {shown.map((exam) => (
              <LibraryCard key={exam.id} exam={exam} />
            ))}
          </div>
        )}
      </div>

      <p className="mt-6 text-xs text-slate-400">
        Syllabi are taken from the official notifications. Exams change: always check the latest notification on the
        official website (linked on each exam).
      </p>
    </div>
  )
}

// A filter button. `active` highlights the chosen one.
function Chip({ active, onClick, children }) {
  return (
    <button
      onClick={onClick}
      className={`rounded-full px-3 py-1 text-sm ring-1 ${
        active ? 'bg-indigo-600 text-white ring-indigo-600' : 'text-slate-600 ring-slate-300 hover:bg-slate-50'
      }`}
    >
      {children}
    </button>
  )
}

// One exam in the library. The whole card opens the exam's page.
function LibraryCard({ exam }) {
  return (
    <Link
      to={`/syllabus/library/${exam.id}`}
      className="flex flex-col rounded-2xl border border-slate-200 bg-white p-4 hover:border-indigo-300"
    >
      <div className="flex items-start justify-between gap-2">
        <h2 className="font-semibold text-slate-800">{exam.short_name}</h2>
        <span className="shrink-0 rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-600">{exam.category_label}</span>
      </div>
      <p className="text-xs text-slate-500">{exam.conducting_body}</p>
      <p className="mt-2 flex-1 text-sm text-slate-600">{exam.description}</p>
      <div className="mt-3 flex items-center justify-between text-xs">
        <span className="text-slate-500">
          {exam.subject_count} subjects · {exam.topic_count} topics
        </span>
        {exam.added_exam_id ? (
          <span className="font-medium text-emerald-700">✓ In your exams</span>
        ) : (
          <span className="font-medium text-indigo-600">View syllabus →</span>
        )}
      </div>
    </Link>
  )
}
