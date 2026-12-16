import { useCallback, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { catalogApi } from '../api/catalog'
import { errorMessage } from '../api/client'
import { ErrorBox } from '../components/AuthLayout'
import BooksPanel from '../components/BooksPanel'
import PastPapers from '../components/PastPapers'
import PatternHistory from '../components/PatternHistory'
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews'
import { useFetch } from '../hooks/useFetch'
import { formatDay } from '../utils/dates'
import { paperPreset } from '../utils/pastPapers'
import { priorityInfo, suggestedPriority } from '../utils/priority'

// Page: one exam from the library. Its pattern, its full syllabus, and "Add to my exams".
export default function LibraryExam() {
  const { catalogId } = useParams() // the :catalogId part of the URL
  // useCallback keeps the same function while the id stays the same, so useFetch loads only once.
  const fetcher = useCallback(() => catalogApi.get(catalogId), [catalogId])
  const { data: exam, loading, error, reload } = useFetch(fetcher)
  const navigate = useNavigate()

  const backLink = (
    <Link to="/syllabus/library" className="text-sm text-indigo-600 hover:underline">
      ← Exam library
    </Link>
  )

  if (loading) return <LoadingState text="Loading syllabus…" />
  if (error) {
    return (
      <div className="space-y-4">
        {backLink}
        {/* A wrong address gives "not found": no point in a retry button then. */}
        {error.includes('not found') ? <EmptyState title="Exam not found" hint="Pick one from the library." /> : <ErrorState message={error} onRetry={reload} />}
      </div>
    )
  }

  return (
    <div>
      {backLink}

      <div className="mt-2 rounded-2xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-2xl font-semibold">{exam.short_name}</h1>
          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-600">{exam.category_label}</span>
        </div>
        <p className="text-sm text-slate-500">
          {exam.name} · {exam.conducting_body}
        </p>
        <p className="mt-3 text-sm text-slate-700">{exam.description}</p>
        <p className="mt-2 text-sm text-slate-700">
          <span className="font-medium">Who can apply: </span>
          {exam.eligibility}
        </p>
        <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm">
          <a href={exam.official_url} target="_blank" rel="noreferrer" className="text-indigo-600 hover:underline">
            Official website ↗
          </a>
          {exam.syllabus_url && (
            <a href={exam.syllabus_url} target="_blank" rel="noreferrer" className="text-indigo-600 hover:underline">
              Official notification / syllabus ↗
            </a>
          )}
        </div>
        <p className="mt-3 text-xs text-slate-400">
          Last checked {formatDay(exam.last_verified)}. {exam.source_note}
        </p>
      </div>

      <AddPanel exam={exam} />

      <h2 className="mt-8 text-lg font-semibold">Exam pattern</h2>
      <div className="mt-3 space-y-3">
        {exam.stages.map((stage, i) => (
          <StageCard key={stage.name} stage={stage} number={i + 1} />
        ))}
      </div>

      <PatternHistory changes={exam.pattern_history} />
      {exam.past_papers.length > 0 && (
        <section>
          <h2 className="mt-8 text-lg font-semibold">📄 Past question papers</h2>
          <p className="mt-1 text-sm text-slate-500">
            Official copies from the exam body.{' '}
            {exam.added_exam_id
              ? 'Solve one, then log your score.'
              : 'Add this exam to your exams to log your scores and see them on each paper.'}
          </p>
          <div className="mt-3">
            <PastPapers
              papers={exam.past_papers}
              // "Log my score" opens the form on this exam's Mock Tests page, filled in.
              onLogScore={
                exam.added_exam_id
                  ? (paper) =>
                      navigate(`/mock-tests/${exam.added_exam_id}`, {
                        state: { preset: paperPreset(exam.short_name, paper, exam.added_exam_id) },
                      })
                  : undefined
              }
            />
          </div>
        </section>
      )}

      <h2 className="mt-8 text-lg font-semibold">Syllabus</h2>
      <p className="mt-1 text-sm text-slate-500">
        {exam.subject_count} subjects · {exam.topic_count} topics. Tap a subject to see its topics.
        {exam.subjects.some((s) => s.materials.length > 0) &&
          ' 📗 = free study material for that topic, from official sources only (NCERT, NIOS, IGNOU and other government sites).'}
        {exam.subjects.some((s) => s.high_priority?.length > 0) &&
          ' High / Low = suggested priority, from how often the topic came up in past papers.'}
      </p>
      <div className="mt-3 space-y-2">
        {exam.subjects.map((s) => (
          <SubjectBlock key={s.name} subject={s} />
        ))}
      </div>

      {exam.books.length > 0 && (
        <>
          <h2 className="mt-8 text-lg font-semibold">Recommended books</h2>
          <p className="mt-1 mb-3 text-sm text-slate-500">Pick your level to see the books that suit you.</p>
          <BooksPanel catalogId={exam.id} books={exam.books} />
        </>
      )}
    </div>
  )
}

// "Add to my exams": copies every subject and topic into a new exam of yours, then opens it.
function AddPanel({ exam }) {
  const navigate = useNavigate() // lets us change the page from code
  const [name, setName] = useState(exam.short_name)
  const [examDate, setExamDate] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function handleAdd(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const mine = await catalogApi.add(exam.id, { name, exam_date: examDate || null })
      navigate(`/syllabus/${mine.id}`) // open the new exam straight away
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <form onSubmit={handleAdd} className="mt-4 rounded-2xl border border-indigo-200 bg-indigo-50/50 p-5">
      {exam.added_exam_id ? (
        <p className="mb-3 text-sm text-emerald-800">
          ✓ Already in your exams.{' '}
          <Link to={`/syllabus/${exam.added_exam_id}`} className="font-medium underline">
            Open it
          </Link>{' '}
          — or add another copy below (e.g. for next year's attempt).
        </p>
      ) : (
        <p className="mb-3 text-sm text-slate-700">
          Add this syllabus to your exams. Every topic starts as "not started"; tick them off as you study.
        </p>
      )}
      <ErrorBox message={error} />
      <div className="grid gap-3 sm:grid-cols-[1fr_auto_auto] sm:items-end">
        <label className="block">
          <span className="mb-1 block text-sm font-medium text-slate-700">Name</span>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
            maxLength={200}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          />
        </label>
        <label className="block">
          <span className="mb-1 block text-sm font-medium text-slate-700">Exam date (optional)</span>
          <input
            type="date"
            value={examDate}
            onChange={(e) => setExamDate(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          />
        </label>
        <button
          type="submit"
          disabled={busy || !name.trim()}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
        >
          {busy ? 'Adding…' : '+ Add to my exams'}
        </button>
      </div>
    </form>
  )
}

// One stage of the exam (e.g. "Prelims") with a small table of its papers.
function StageCard({ stage, number }) {
  // Only show the columns that at least one paper fills in.
  const has = (key) => stage.papers.some((p) => p[key] != null)
  const cols = [
    ['questions', 'Questions'],
    ['marks', 'Marks'],
    ['duration_min', 'Minutes'],
    ['negative', 'Negative marking'],
  ].filter(([key]) => has(key))

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-medium text-slate-800">
          {number}. {stage.name}
        </h3>
        {stage.qualifying && (
          <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs text-amber-800">Qualifying only</span>
        )}
      </div>
      {stage.papers.length > 0 && (
        // overflow-x-auto: on a narrow phone the table scrolls sideways instead of breaking the page
        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs text-slate-500">
              <tr>
                <th className="py-1 pr-3 font-medium">Paper / section</th>
                {cols.map(([key, label]) => (
                  <th key={key} className="py-1 pr-3 font-medium">
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="text-slate-700">
              {stage.papers.map((p) => (
                <tr key={p.name} className="border-t border-slate-100">
                  <td className="py-1.5 pr-3">{p.name}</td>
                  {cols.map(([key]) => (
                    <td key={key} className="py-1.5 pr-3 whitespace-nowrap">
                      {p[key] ?? '–'}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {stage.note && <p className="mt-2 text-xs text-slate-500">{stage.note}</p>}
    </div>
  )
}

// A subject that opens to show its topics. <details> is a built-in HTML open/close box: no state needed.
function SubjectBlock({ subject }) {
  return (
    <details className="group rounded-xl border border-slate-200 bg-white">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-4 py-3">
        <span className="font-medium text-slate-800">
          {subject.name}
          {subject.stage && <span className="ml-2 text-xs font-normal text-slate-400">{subject.stage}</span>}
        </span>
        <span className="shrink-0 text-xs text-slate-500">
          {subject.topics.length} topics <span className="inline-block transition group-open:rotate-90">›</span>
        </span>
      </summary>
      <ul className="list-disc space-y-1 border-t border-slate-100 px-4 py-3 pl-8 text-sm text-slate-700">
        {subject.topics.map((t) => (
          <li key={t}>
            {t}
            <SuggestedTag value={suggestedPriority(subject, t)} />
            {/* Free official chapters for this topic, if we have any. */}
            {subject.materials
              .filter((m) => m.topic === t)
              .map((m) => (
                <a
                  key={m.url}
                  href={m.url}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-0.5 block text-xs text-emerald-700 hover:underline"
                >
                  📗 {m.title} ↗
                </a>
              ))}
          </li>
        ))}
      </ul>
    </details>
  )
}

// A small "High / Low" tag next to a library topic. Medium is the normal case, so it isn't shown
// here (it would be on almost every line); your own copy of the exam shows all three.
function SuggestedTag({ value }) {
  const info = priorityInfo(value)
  if (!info || value === 'medium') return null
  return (
    <span
      title="Suggested priority, from how often this topic came up in past papers"
      className={`ml-2 rounded-full border border-dashed border-current px-1.5 text-[11px] ${info.style}`}
    >
      {info.label}
    </span>
  )
}
