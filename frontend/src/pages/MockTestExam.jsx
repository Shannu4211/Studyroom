import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { errorMessage } from '../api/client'
import { mockTestsApi } from '../api/mockTests'
import { syllabusApi } from '../api/syllabus'
import { ErrorBox } from '../components/AuthLayout'
import ConfirmDialog from '../components/ConfirmDialog'
import ExamPapers from '../components/ExamPapers'
import MockTestCard from '../components/MockTestCard'
import MockTestForm from '../components/MockTestForm'
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews'
import TrendChart from '../components/TrendChart'
import { useFetch } from '../hooks/useFetch'
import { formatPercent } from '../utils/mockTests'
import { paperPreset } from '../utils/pastPapers'

const PAGE_SIZE = 20

// Page: the mock tests of ONE of your exams (update #24), or "all" of them.
// For an exam: its official past papers (open one, solve it, "Log my score"), then your scores, the trend
// chart and your weak subjects. You get here by clicking an exam on the Mock Tests page.
export default function MockTestExam() {
  const { examId: routeExam } = useParams() // an exam's id, or "all"
  const examId = routeExam === 'all' ? '' : routeExam
  const [version, setVersion] = useState(0) // goes up after every change, so the summary reloads

  const exams = useFetch(syllabusApi.listExams)
  const subjects = useFetch(syllabusApi.listAllSubjects)

  const summaryFetcher = useCallback(() => mockTestsApi.summary(examId), [examId])
  const summary = useFetch(summaryFetcher, version)

  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')

  // "Log my score" on a past paper opens this page with the paper's details in the router state.
  // We keep them once, then clear the state, so reloading the page doesn't open the form again.
  const location = useLocation()
  const navigate = useNavigate()
  const [preset, setPreset] = useState(() => location.state?.preset ?? null)
  useEffect(() => {
    if (location.state?.preset) navigate('.', { replace: true, state: null })
  }, [location.state, navigate])

  const [adding, setAdding] = useState(Boolean(preset))
  const openForm = (startWith) => {
    setPreset(startWith) // what to pre-fill (a past paper, or just this exam), or null
    setAdding(true)
  }
  const closeForm = () => {
    setAdding(false)
    setPreset(null) // the next "+ Add test" starts empty
  }
  // The form opens at the top, but "Log my score" is further down the page: scroll up to it.
  const formRef = useRef(null)
  useEffect(() => {
    if (adding) formRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, [adding])
  const [editingId, setEditingId] = useState(null)
  const [toDelete, setToDelete] = useState(null)
  const [deleting, setDeleting] = useState(false)
  const [actionError, setActionError] = useState('')

  // Load the first page of tests whenever the exam filter changes or something was saved.
  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError('')
    mockTestsApi
      .list(examId, 0, PAGE_SIZE)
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
  }, [examId, version])

  const refresh = () => setVersion((v) => v + 1)

  async function loadMore() {
    setLoadingMore(true)
    setActionError('')
    try {
      const data = await mockTestsApi.list(examId, items.length, PAGE_SIZE)
      setItems((prev) => [...prev, ...data.items.filter((t) => !prev.some((p) => p.id === t.id))])
      setTotal(data.total)
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setLoadingMore(false)
    }
  }

  async function create(data) {
    await mockTestsApi.create(data) // if this fails, the form shows the error
    closeForm()
    refresh()
  }

  async function update(id, data) {
    await mockTestsApi.update(id, data)
    setEditingId(null)
    refresh()
  }

  async function confirmDelete() {
    setDeleting(true)
    setActionError('')
    try {
      await mockTestsApi.remove(toDelete.id)
      refresh()
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setToDelete(null)
      setDeleting(false)
    }
  }

  const formProps = { exams: exams.data ?? [], subjects: subjects.data ?? [] }
  const s = summary.data
  const exam = exams.data?.find((x) => x.id === examId) ?? null
  if (examId && exams.data && !exam) {
    return (
      <div>
        <ErrorState message="This exam wasn't found. It may have been deleted." />
        <Link to="/mock-tests" className="mt-4 inline-block text-sm text-indigo-600 hover:underline">
          ← Back to Mock Tests
        </Link>
      </div>
    )
  }

  return (
    <div>
      <Link to="/mock-tests" className="text-sm text-slate-500 hover:text-indigo-600">
        ← Mock Tests
      </Link>
      <div className="mt-2 flex items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">{exam ? exam.name : 'All my tests'}</h1>
          <p className="mt-1 text-sm text-slate-500">
            {exam
              ? 'Open an official past paper, solve it, then log your score. Or add a test you took elsewhere.'
              : 'Every mock test you logged, for all your exams.'}
          </p>
        </div>
        {!adding && (
          <button
            onClick={() => openForm(exam ? { exam_id: exam.id } : null)}
            className="shrink-0 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            {exam ? '+ Add a test taken elsewhere' : '+ Add test'}
          </button>
        )}
      </div>

      {/* Wait for your exams, so a pre-filled form can pick the right one. */}
      {adding && !exams.loading && (
        <div ref={formRef} className="mt-6 scroll-mt-4">
          <MockTestForm {...formProps} preset={preset} onSave={create} onCancel={closeForm} />
        </div>
      )}

      {/* The exam's official past papers, with your score on each one you logged */}
      {exam && (
        <section className="mt-6">
          <h2 className="text-lg font-semibold">📄 Past papers</h2>
          <div className="mt-3">
            <ExamPapers examId={exam.id} refreshKey={version} onLogScore={(paper) => openForm(paperPreset(exam.name, paper, exam.id))} />
          </div>
        </section>
      )}

      {/* Summary */}
      <div className="mt-6 space-y-4">
        {summary.error && !s && <ErrorState message={summary.error} onRetry={summary.reload} />}
        {s && s.count > 0 && (
          <>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <StatCard label="Tests taken" value={s.count} />
              <StatCard label="Average score" value={formatPercent(s.average_score_percent)} />
              <StatCard label="Best score" value={formatPercent(s.best.score_percent)} hint={s.best.name} />
              <StatCard label="Average accuracy" value={formatPercent(s.average_accuracy_percent)} />
            </div>

            <section className="rounded-2xl border border-slate-200 bg-white p-5">
              <h2 className="font-medium">Trend {s.count > s.trend.length && <span className="text-sm font-normal text-slate-500">(last {s.trend.length} tests)</span>}</h2>
              <div className="mt-3">
                {s.trend.length < 2 ? (
                  <p className="text-sm text-slate-500">Add one more test to see your trend.</p>
                ) : (
                  <TrendChart points={s.trend} />
                )}
              </div>
            </section>

            {s.subject_performance.length > 0 && (
              <section className="rounded-2xl border border-slate-200 bg-white p-5">
                <h2 className="font-medium">Subject performance</h2>
                <p className="mt-1 text-xs text-slate-500">Average score per subject, from the marks per subject you entered. Weakest first.</p>
                <ul className="mt-3 space-y-3">
                  {s.subject_performance.map((p) => (
                    <li key={p.subject_id ?? p.name}>
                      <div className="flex justify-between gap-2 text-sm">
                        <span className="truncate font-medium">{p.name}</span>
                        <span className="shrink-0 text-slate-600">
                          {formatPercent(p.average_percent)} · {p.tests} {p.tests === 1 ? 'test' : 'tests'}
                        </span>
                      </div>
                      <div className="mt-1 h-2 overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
                        <div className={`h-full rounded-full ${p.average_percent >= 60 ? 'bg-emerald-500' : p.average_percent >= 40 ? 'bg-amber-400' : 'bg-rose-400'}`} style={{ width: `${Math.max(0, Math.min(100, p.average_percent))}%` }} />
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {s.weak_subjects.length > 0 && (
              <section className="rounded-2xl border border-slate-200 bg-white p-5">
                <h2 className="font-medium">Most often weak</h2>
                <div className="mt-3 flex flex-wrap gap-2 text-sm">
                  {s.weak_subjects.map((w) => (
                    <span key={w.id} className="rounded-full bg-rose-50 px-3 py-1 text-rose-800">
                      {w.name} <span className="font-semibold">×{w.count}</span>
                    </span>
                  ))}
                </div>
              </section>
            )}
          </>
        )}
      </div>

      {/* The tests */}
      <div className="mt-6 space-y-3">
        <ErrorBox message={actionError} />
        {loading && items.length === 0 && <LoadingState text="Loading your mock tests…" />}
        {!loading && error && <ErrorState message={error} onRetry={refresh} />}
        {!loading && !error && items.length === 0 && (
          <EmptyState title="No mock tests yet" hint={exam ? 'Log your score on a past paper above, or add a test you took elsewhere.' : 'Add a test after your next mock to start tracking your scores.'} />
        )}

        {!error &&
          items.map((test) =>
            editingId === test.id ? (
              <MockTestForm key={test.id} {...formProps} initial={test} onSave={(data) => update(test.id, data)} onCancel={() => setEditingId(null)} />
            ) : (
              <MockTestCard key={test.id} test={test} onEdit={() => setEditingId(test.id)} onDelete={() => setToDelete(test)} />
            ),
          )}
        {!error && items.length < total && (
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

      {toDelete && (
        <ConfirmDialog
          title={`Delete "${toDelete.name}"?`}
          message="You can't undo this."
          busy={deleting}
          onConfirm={confirmDelete}
          onCancel={() => setToDelete(null)}
        />
      )}
    </div>
  )
}

function StatCard({ label, value, hint }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-1 text-xl font-semibold">{value}</p>
      {hint && <p className="mt-0.5 truncate text-xs text-slate-400">{hint}</p>}
    </div>
  )
}
