import { useState } from 'react'
import { Link } from 'react-router-dom'
import { errorMessage } from '../api/client'
import { readinessApi } from '../api/readiness'
import { syllabusApi } from '../api/syllabus'
import { ErrorBox } from '../components/AuthLayout'
import ConfirmDialog from '../components/ConfirmDialog'
import ProgressBar from '../components/ProgressBar'
import { ReadinessBadge } from '../components/Readiness'
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews'
import { useFetch } from '../hooks/useFetch'
import { daysLeft, daysLeftText, formatDay, todayISO } from '../utils/dates'

// Page: the list of the user's exams.
// Outside the component, so useFetch gets the same function every render.
const loadReadiness = () => readinessApi.list(todayISO())

export default function Syllabus() {
  // Load the exams. `syllabusApi.listExams` lives outside the component, so its identity is stable.
  const { data: exams, loading, error, reload } = useFetch(syllabusApi.listExams)
  // Readiness scores of all exams in one request; a failure here just hides the badges.
  const scores = useFetch(loadReadiness, exams?.length ?? 0) // reload when an exam is added or deleted
  const readinessOf = (examId) => scores.data?.find((r) => r.exam_id === examId) ?? null

  const [adding, setAdding] = useState(false) // is the "new exam" form open?
  const [editingId, setEditingId] = useState(null) // id of the exam being edited
  const [toDelete, setToDelete] = useState(null) // exam waiting for delete confirmation
  const [deleting, setDeleting] = useState(false)
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')

  async function createExam(data) {
    await syllabusApi.createExam(data)
    setAdding(false)
    reload(true) // true = refresh quietly, no spinner
  }

  async function updateExam(id, data) {
    await syllabusApi.updateExam(id, data)
    setEditingId(null)
    reload(true)
  }

  // Copy an exam with its subjects and topics; the copy starts with no progress.
  async function duplicateExam(exam) {
    setActionError('')
    setNotice('')
    try {
      const copy = await syllabusApi.duplicateExam(exam.id)
      setNotice(`Copied "${exam.name}" as "${copy.name}". Rename it with Edit.`)
      reload(true)
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  async function confirmDelete() {
    setDeleting(true)
    setActionError('')
    try {
      await syllabusApi.deleteExam(toDelete.id)
      setToDelete(null)
      reload(true)
    } catch (err) {
      setToDelete(null)
      setActionError(errorMessage(err))
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Syllabus</h1>
          <p className="mt-1 text-sm text-slate-500">Your exams, subjects and topics in one place.</p>
        </div>
        {!adding && (
          <div className="flex shrink-0 flex-wrap justify-end gap-2">
            <Link
              to="/syllabus/library"
              className="rounded-lg px-4 py-2 text-sm font-medium text-indigo-700 ring-1 ring-indigo-200 hover:bg-indigo-50"
            >
              📖 Exam library
            </Link>
            <button
              onClick={() => setAdding(true)}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
            >
              + New exam
            </button>
          </div>
        )}
      </div>

      <div className="mt-6 space-y-4">
        <ErrorBox message={actionError} />
        {notice && <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{notice}</p>}

        {adding && <ExamForm submitLabel="Create exam" onSave={createExam} onCancel={() => setAdding(false)} />}

        {loading && <LoadingState text="Loading your exams…" />}
        {!loading && error && <ErrorState message={error} onRetry={reload} />}
        {!loading && !error && exams?.length === 0 && !adding && (
          <>
            <EmptyState title="No exams yet" hint='Click "New exam" to add your first one, e.g. "UPSC CSE 2027".' />
            <Link
              to="/syllabus/library"
              className="block rounded-2xl border border-indigo-200 bg-indigo-50/50 p-4 text-sm text-indigo-800 hover:bg-indigo-50"
            >
              <span className="font-medium">Preparing for UPSC, SSC, Banking, Railways or Defence?</span> Start from a
              ready-made syllabus in the 📖 Exam library →
            </Link>
          </>
        )}

        {!loading &&
          !error &&
          exams?.map((exam) =>
            editingId === exam.id ? (
              <ExamForm
                key={exam.id}
                initial={exam}
                submitLabel="Save"
                onSave={(data) => updateExam(exam.id, data)}
                onCancel={() => setEditingId(null)}
              />
            ) : (
              <ExamCard
                key={exam.id}
                exam={exam}
                readiness={readinessOf(exam.id)}
                onEdit={() => setEditingId(exam.id)}
                onDuplicate={() => duplicateExam(exam)}
                onDelete={() => setToDelete(exam)}
              />
            ),
          )}
      </div>

      {toDelete && (
        <ConfirmDialog
          title={`Delete "${toDelete.name}"?`}
          message="This also deletes all its subjects and topics. You can't undo this."
          busy={deleting}
          onConfirm={confirmDelete}
          onCancel={() => setToDelete(null)}
        />
      )}
    </div>
  )
}

// One exam in the list. Props: the exam, plus functions to call on edit / delete.
function ExamCard({ exam, readiness, onEdit, onDuplicate, onDelete }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5">
      <div className="flex items-start justify-between gap-3">
        <Link to={`/syllabus/${exam.id}`} className="min-w-0 flex-1">
          <h2 className="truncate text-lg font-medium text-slate-800 hover:text-indigo-700">{exam.name}</h2>
          {exam.exam_date && (
            <p className="mt-0.5 text-sm text-slate-500">
              {formatDay(exam.exam_date)} ·{' '}
              <span className={daysLeft(exam.exam_date) < 0 ? 'text-slate-400' : 'font-medium text-indigo-600'}>
                {daysLeftText(exam.exam_date)}
              </span>
            </p>
          )}
        </Link>
        <div className="flex shrink-0 gap-1">
          <button onClick={onEdit} className="rounded-lg px-2 py-1 text-sm text-slate-500 hover:bg-slate-100">
            Edit
          </button>
          <button onClick={onDuplicate} title="Copy subjects and topics into a new exam" className="rounded-lg px-2 py-1 text-sm text-slate-500 hover:bg-slate-100">
            Copy
          </button>
          <button onClick={onDelete} className="rounded-lg px-2 py-1 text-sm text-red-600 hover:bg-red-50">
            Delete
          </button>
        </div>
      </div>
      <div className="mt-4">
        <ProgressBar progress={exam.progress} />
      </div>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        <Link to={`/syllabus/${exam.id}`} className="text-sm font-medium text-indigo-600 hover:underline">
          Open syllabus →
        </Link>
        <span className="flex flex-wrap items-center gap-2">
          {/* The library has a newer version of this syllabus (update #22) */}
          {exam.update_available && (
            <Link to={`/syllabus/${exam.id}`} className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800 hover:bg-amber-200">
              📢 Syllabus updated
            </Link>
          )}
          <ReadinessBadge readiness={readiness} />
        </span>
      </div>
    </div>
  )
}

// Form used for both creating and editing an exam.
// `initial` is only passed when editing.
function ExamForm({ initial, submitLabel, onSave, onCancel }) {
  const [name, setName] = useState(initial?.name ?? '')
  const [examDate, setExamDate] = useState(initial?.exam_date ?? '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(e) {
    e.preventDefault() // stop the browser from reloading the page
    setBusy(true)
    setError('')
    try {
      // An empty date input means "no date" → send null.
      await onSave({ name, exam_date: examDate || null })
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-2xl border border-indigo-200 bg-white p-5">
      <ErrorBox message={error} />
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block">
          <span className="mb-1 block text-sm font-medium text-slate-700">Exam name</span>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)} // controlled input: state is the source of truth
            required
            maxLength={200}
            autoFocus
            placeholder="e.g. UPSC CSE 2027"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          />
        </label>
        <label className="block">
          <span className="mb-1 block text-sm font-medium text-slate-700">Exam date (optional)</span>
          <input
            type="date"
            value={examDate}
            onChange={(e) => setExamDate(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          />
        </label>
      </div>
      <div className="mt-4 flex justify-end gap-2">
        <button type="button" onClick={onCancel} className="rounded-lg px-4 py-2 text-sm text-slate-600 hover:bg-slate-100">
          Cancel
        </button>
        <button
          type="submit"
          disabled={busy}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
        >
          {busy ? 'Saving…' : submitLabel}
        </button>
      </div>
    </form>
  )
}
