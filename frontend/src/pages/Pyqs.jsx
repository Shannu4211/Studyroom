import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import api, { errorMessage } from '../api/client'
import { syllabusApi } from '../api/syllabus'
import { ErrorBox } from '../components/AuthLayout'
import ConfirmDialog from '../components/ConfirmDialog'
import ExamPapers from '../components/ExamPapers'
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews'
import SubjectTopicPicker from '../components/SubjectTopicPicker'
import { useDebouncedValue } from '../hooks/useDebouncedValue'
import { pyqPreset } from '../utils/pastPapers'

const PAGE_SIZE = 20
const STATUSES = [
  { value: 'unattempted', label: 'Not tried', style: 'bg-slate-100 text-slate-600' },
  { value: 'correct', label: 'Correct', style: 'bg-emerald-50 text-emerald-700' },
  { value: 'wrong', label: 'Wrong', style: 'bg-rose-50 text-rose-700' },
]
const clean = (params) => Object.fromEntries(Object.entries(params).filter(([, v]) => v !== '' && v != null))
const pyqsApi = {
  list: (params) => api.get('/api/pyqs', { params: clean(params) }).then((r) => r.data),
  create: (data) => api.post('/api/pyqs', data).then((r) => r.data),
  update: (id, data) => api.patch(`/api/pyqs/${id}`, data).then((r) => r.data),
  remove: (id) => api.delete(`/api/pyqs/${id}`),
}

// Page: previous-year questions, with how you did and which ones to redo.
export default function Pyqs() {
  const [search, setSearch] = useState('')
  const q = useDebouncedValue(search, 300)
  const [status, setStatus] = useState('')
  const [redoOnly, setRedoOnly] = useState(false)
  const [year, setYear] = useState('')

  const [data, setData] = useState(null) // { items, total, counts }
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reloadKey, setReloadKey] = useState(0)
  const [adding, setAdding] = useState(false)
  const [preset, setPreset] = useState(null) // year / paper / paper_url filled in from a past paper
  const [exams, setExams] = useState([])
  const [paperExam, setPaperExam] = useState('')
  const formRef = useRef(null)
  const location = useLocation()
  const navigate = useNavigate()

  // Your exams, for the "Previous year papers" picker.
  useEffect(() => {
    syllabusApi
      .listExams()
      .then((list) => {
        setExams(list)
        if (list.length) setPaperExam((cur) => cur || list[0].id)
      })
      .catch(() => {}) // the papers section is a bonus; the notebook still works without it
  }, [])

  // Coming from an exam page with "Note a question": open the form once, then clear the router state.
  useEffect(() => {
    const p = location.state?.preset
    if (p) {
      setPreset(p)
      setAdding(true)
      navigate(location.pathname, { replace: true, state: null })
    }
  }, [location, navigate])

  function openForm(p) {
    setPreset(p)
    setAdding(true)
    setTimeout(() => formRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50)
  }
  const [editing, setEditing] = useState(null)
  const [toDelete, setToDelete] = useState(null)
  const [actionError, setActionError] = useState('')

  const filters = { q, status, redo: redoOnly ? true : '', year }

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError('')
    pyqsApi
      .list({ q, status, redo: redoOnly ? true : '', year, limit: PAGE_SIZE })
      .then((d) => !cancelled && setData(d))
      .catch((err) => !cancelled && setError(errorMessage(err)))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [q, status, redoOnly, year, reloadKey])

  const refresh = () => setReloadKey((k) => k + 1)

  async function loadMore() {
    try {
      const more = await pyqsApi.list({ ...filters, skip: data.items.length, limit: PAGE_SIZE })
      setData((d) => ({ ...more, items: [...d.items, ...more.items.filter((m) => !d.items.some((i) => i.id === m.id))] }))
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  // Quick change of the result or the "redo" flag, right from the list.
  async function quickUpdate(pyq, changes) {
    setActionError('')
    try {
      await pyqsApi.update(pyq.id, changes)
      refresh()
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  async function confirmDelete() {
    try {
      await pyqsApi.remove(toDelete.id)
      refresh()
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setToDelete(null)
    }
  }

  const c = data?.counts
  return (
    <div>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">PYQs</h1>
          <p className="mt-1 text-sm text-slate-500">Previous-year questions: how you did, and which ones to redo.</p>
        </div>
        {!adding && (
          <button onClick={() => openForm(null)} className="shrink-0 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700">
            + Add PYQ
          </button>
        )}
      </div>

      {exams.length > 0 && (
        <section className="mt-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold">Previous year papers</h2>
            <select value={paperExam} onChange={(e) => setPaperExam(e.target.value)} aria-label="Exam" className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm">
              {exams.map((e) => (
                <option key={e.id} value={e.id}>{e.name}</option>
              ))}
            </select>
          </div>
          <p className="mt-1 text-sm text-slate-500">Official papers. Open one, and note the questions you want to remember.</p>
          <div className="mt-3">
            {paperExam && <ExamPapers examId={paperExam} refreshKey={reloadKey} onNote={(paper) => openForm(pyqPreset(paper))} />}
          </div>
        </section>
      )}

      {adding && (
        <div className="mt-6" ref={formRef}>
          <PyqForm
            preset={preset}
            onCancel={() => setAdding(false)}
            onSave={async (d) => {
              await pyqsApi.create(d)
              setAdding(false)
              refresh()
            }}
          />
        </div>
      )}

      {c && c.total > 0 && (
        <div className="mt-6 flex flex-wrap gap-2 text-sm">
          <span className="rounded-full bg-slate-100 px-3 py-1">Total: <b>{c.total}</b></span>
          <span className="rounded-full bg-emerald-50 px-3 py-1 text-emerald-700">Correct: <b>{c.correct}</b></span>
          <span className="rounded-full bg-rose-50 px-3 py-1 text-rose-700">Wrong: <b>{c.wrong}</b></span>
          <span className="rounded-full bg-slate-100 px-3 py-1">Not tried: <b>{c.unattempted}</b></span>
          <span className="rounded-full bg-amber-50 px-3 py-1 text-amber-800">To redo: <b>{c.redo}</b></span>
        </div>
      )}

      <h2 className="mt-8 text-lg font-semibold">My question notebook</h2>
      <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:flex-wrap">
        <input type="search" value={search} onChange={(e) => setSearch(e.target.value)} maxLength={100} placeholder="Search question, paper or notes…" aria-label="Search PYQs" className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500 sm:min-w-60" />
        <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Result" className="rounded-lg border border-slate-300 bg-white px-3 py-2">
          <option value="">Any result</option>
          {STATUSES.map((s) => (
            <option key={s.value} value={s.value}>{s.label}</option>
          ))}
        </select>
        <input type="number" value={year} onChange={(e) => setYear(e.target.value)} min="1950" max="2100" placeholder="Year" aria-label="Year" className="w-28 rounded-lg border border-slate-300 bg-white px-3 py-2" />
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={redoOnly} onChange={(e) => setRedoOnly(e.target.checked)} className="h-4 w-4 accent-indigo-600" />
          To redo only
        </label>
      </div>

      <div className="mt-6 space-y-3">
        <ErrorBox message={actionError} />
        {loading && !data && <LoadingState text="Loading PYQs…" />}
        {error && <ErrorState message={error} onRetry={refresh} />}
        {!error && data && data.items.length === 0 && (
          <EmptyState title={c?.total ? 'No PYQs match' : 'No PYQs yet'} hint={c?.total ? 'Try other filters.' : 'Open a paper above and note a question, or click "Add PYQ".'} />
        )}
        {!error &&
          data?.items.map((p) =>
            editing === p.id ? (
              <PyqForm
                key={p.id}
                initial={p}
                onCancel={() => setEditing(null)}
                onSave={async (d) => {
                  await pyqsApi.update(p.id, d)
                  setEditing(null)
                  refresh()
                }}
              />
            ) : (
              <div key={p.id} className="rounded-2xl border border-slate-200 bg-white p-4">
                <div className="flex items-start gap-2">
                  <div className="min-w-0 flex-1">
                    <p className="text-xs text-slate-500">
                      {p.year}
                      {p.paper && ` · ${p.paper}`}
                      {p.question_no && ` · Q${p.question_no}`}
                      {(p.topic_name || p.subject_name) && ` · 📚 ${p.topic_name ?? p.subject_name}`}
                    </p>
                    {p.question && <p className="mt-1 whitespace-pre-line wrap-break-word">{p.question}</p>}
                    {!p.question && <p className="mt-1 text-slate-600">Question {p.question_no} of the paper</p>}
                    {p.paper_url && (
                      <a href={p.paper_url} target="_blank" rel="noreferrer" className="mt-1 inline-block text-sm text-indigo-600 hover:underline">
                        Open paper ↗
                      </a>
                    )}
                    {p.notes && <p className="mt-1 whitespace-pre-line wrap-break-word text-sm text-slate-600">{p.notes}</p>}
                  </div>
                  <button onClick={() => setEditing(p.id)} className="rounded-lg px-2 py-1 text-sm text-slate-500 hover:bg-slate-100">Edit</button>
                  <button onClick={() => setToDelete(p)} aria-label="Delete PYQ" className="rounded-lg px-2 py-1 text-sm text-red-600 hover:bg-red-50">✕</button>
                </div>
                <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
                  {STATUSES.map((s) => (
                    <button key={s.value} onClick={() => quickUpdate(p, { status: s.value })} aria-pressed={p.status === s.value} className={`rounded-full px-2.5 py-1 ${p.status === s.value ? `${s.style} ring-1 ring-slate-300` : 'text-slate-500 hover:bg-slate-100'}`}>
                      {s.label}
                    </button>
                  ))}
                  <button onClick={() => quickUpdate(p, { redo: !p.redo })} aria-pressed={p.redo} className={`ml-auto rounded-full px-2.5 py-1 ${p.redo ? 'bg-amber-100 text-amber-800' : 'text-slate-500 hover:bg-slate-100'}`}>
                    {p.redo ? '🔁 To redo' : 'Mark to redo'}
                  </button>
                </div>
              </div>
            ),
          )}
        {!error && data && data.items.length < data.total && (
          <div className="text-center">
            <button onClick={loadMore} className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm hover:bg-slate-50">
              Load more ({data.total - data.items.length} left)
            </button>
          </div>
        )}
      </div>

      {toDelete && <ConfirmDialog title="Delete this PYQ?" message="You can't undo this." onConfirm={confirmDelete} onCancel={() => setToDelete(null)} />}
    </div>
  )
}

const inputClass = 'w-full rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100'

function PyqForm({ initial, preset, onSave, onCancel }) {
  const start = initial ?? preset // an existing PYQ, or a past paper to note a question from
  const [year, setYear] = useState(String(start?.year ?? new Date().getFullYear() - 1))
  const [paper, setPaper] = useState(start?.paper ?? '')
  const [questionNo, setQuestionNo] = useState(initial?.question_no ?? '')
  const [question, setQuestion] = useState(initial?.question ?? '')
  const [notes, setNotes] = useState(initial?.notes ?? '')
  const [link, setLink] = useState({ subjectId: initial?.subject_id ?? '', topicId: initial?.topic_id ?? '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      if (!question.trim() && !questionNo.trim()) {
        setError('Write the question, or its number in the paper')
        setBusy(false)
        return
      }
      const data = { year: Number(year), paper, question, question_no: questionNo.trim(), notes, subject_id: link.subjectId || null, topic_id: link.topicId || null }
      if (!initial && preset?.paper_url) data.paper_url = preset.paper_url // only when creating
      await onSave(data)
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3 rounded-2xl border border-indigo-200 bg-white p-5">
      <ErrorBox message={error} />
      {(initial?.paper_title || (!initial && preset?.paper_title)) && (
        <p className="rounded-lg bg-indigo-50 px-3 py-2 text-sm text-indigo-800">📄 Linked paper: {initial?.paper_title ?? preset.paper_title}</p>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="block">
          <span className="mb-1 block text-sm font-medium text-slate-700">Year</span>
          <input type="number" value={year} onChange={(e) => setYear(e.target.value)} required min="1950" max="2100" className={inputClass} />
        </label>
        <label className="block">
          <span className="mb-1 block text-sm font-medium text-slate-700">Paper (optional)</span>
          <input value={paper} onChange={(e) => setPaper(e.target.value)} maxLength={50} placeholder="e.g. Prelims GS 1" className={inputClass} />
        </label>
      </div>
      <label className="block">
        <span className="mb-1 block text-sm font-medium text-slate-700">Question number (optional)</span>
        <input value={questionNo} onChange={(e) => setQuestionNo(e.target.value)} maxLength={20} placeholder="e.g. 45" className={inputClass} />
      </label>
      <label className="block">
        <span className="mb-1 block text-sm font-medium text-slate-700">Question (optional if you gave the number)</span>
        <textarea value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={2000} rows={3} className={inputClass} />
      </label>
      <label className="block">
        <span className="mb-1 block text-sm font-medium text-slate-700">Notes (optional)</span>
        <textarea value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={1000} rows={2} placeholder="Answer, where you went wrong…" className={inputClass} />
      </label>
      <div>
        <span className="mb-1 block text-sm font-medium text-slate-700">Subject / topic (optional)</span>
        <SubjectTopicPicker subjectId={link.subjectId} topicId={link.topicId} onChange={setLink} />
      </div>
      <div className="flex justify-end gap-2">
        <button type="button" onClick={onCancel} className="rounded-lg px-4 py-2 text-sm text-slate-600 hover:bg-slate-100">Cancel</button>
        <button type="submit" disabled={busy} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60">
          {busy ? 'Saving…' : initial ? 'Save' : 'Add PYQ'}
        </button>
      </div>
    </form>
  )
}
