import { useCallback, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { errorMessage } from '../api/client'
import { syllabusApi } from '../api/syllabus'
import { ErrorBox } from '../components/AuthLayout'
import ConfirmDialog from '../components/ConfirmDialog'
import ImportPanel from '../components/ImportPanel'
import ProgressBar from '../components/ProgressBar'
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews'
import SubjectCard from '../components/SubjectCard'
import { useFetch } from '../hooks/useFetch'
import { daysLeftText, formatDay } from '../utils/dates'
import { moveItem } from '../utils/subjects'

// Page: one exam with its subjects (each subject opens to show its topics).
export default function ExamDetail() {
  const { examId } = useParams() // the :examId part of the URL

  // There is no "get one exam" endpoint (a user has at most 20 exams), so we load the list and pick one.
  const examFetcher = useCallback(() => syllabusApi.listExams().then((list) => list.find((e) => e.id === examId) ?? null), [examId])
  const exam = useFetch(examFetcher)

  const subjectsFetcher = useCallback(() => syllabusApi.listSubjects(examId), [examId])
  const subjects = useFetch(subjectsFetcher)

  const [newName, setNewName] = useState('')
  const [adding, setAdding] = useState(false)
  const [toDelete, setToDelete] = useState(null)
  const [deleting, setDeleting] = useState(false)
  const [actionError, setActionError] = useState('')

  // Called by children when topics change: refresh subjects (and the exam) quietly.
  const [showImport, setShowImport] = useState(false)
  const [copyNote, setCopyNote] = useState('')

  // Copy the syllabus as text, e.g. to send to a friend, who pastes it with "Import topics".
  async function copyAsText() {
    setCopyNote('')
    try {
      const { text } = await syllabusApi.outline(examId)
      await navigator.clipboard.writeText(text)
      setCopyNote('Copied! Paste it anywhere, or into "Import topics" of another exam.')
    } catch (err) {
      setCopyNote(err?.response ? errorMessage(err) : "Couldn't copy: your browser blocked the clipboard.")
    }
  }

  // ▲ ▼ on a subject: show the new order at once, then save it (reload if saving fails).
  async function moveSubject(index, direction) {
    const next = moveItem(subjects.data, index, direction)
    if (next === subjects.data) return
    subjects.setData(next)
    try {
      await syllabusApi.reorderSubjects(examId, next.map((s) => s.id))
    } catch (err) {
      setActionError(errorMessage(err))
      subjects.reload(true)
    }
  }

  const refreshProgress = () => {
    subjects.reload(true)
    exam.reload(true)
  }

  async function addSubject(e) {
    e.preventDefault()
    if (!newName.trim()) return
    setAdding(true)
    setActionError('')
    try {
      await syllabusApi.createSubject(examId, newName)
      setNewName('')
      subjects.reload(true)
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setAdding(false)
    }
  }

  async function confirmDelete() {
    setDeleting(true)
    try {
      await syllabusApi.deleteSubject(toDelete.id)
      setToDelete(null)
      refreshProgress()
    } catch (err) {
      setToDelete(null)
      setActionError(errorMessage(err))
    } finally {
      setDeleting(false)
    }
  }

  const backLink = (
    <Link to="/syllabus" className="text-sm text-indigo-600 hover:underline">
      ← All exams
    </Link>
  )

  if (exam.loading) return <LoadingState text="Loading exam…" />
  if (exam.error) {
    return (
      <div className="space-y-4">
        {backLink}
        <ErrorState message={exam.error} onRetry={exam.reload} />
      </div>
    )
  }
  if (!exam.data) {
    return (
      <div className="space-y-4">
        {backLink}
        <EmptyState title="Exam not found" hint="It may have been deleted." />
      </div>
    )
  }

  const { name, exam_date, progress } = exam.data

  return (
    <div>
      {backLink}
      <div className="mt-2 rounded-2xl border border-slate-200 bg-white p-5">
        <h1 className="text-2xl font-semibold">{name}</h1>
        {exam_date && (
          <p className="mt-1 text-sm text-slate-500">
            {formatDay(exam_date)} · <span className="font-medium text-indigo-600">{daysLeftText(exam_date)}</span>
          </p>
        )}
        <div className="mt-4">
          <ProgressBar progress={progress} />
        </div>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <button onClick={() => setShowImport(!showImport)} className="rounded-lg px-3 py-1.5 text-sm text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50">
          {showImport ? 'Hide import' : 'Import topics'}
        </button>
        <button onClick={copyAsText} className="rounded-lg px-3 py-1.5 text-sm text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50">
          Copy as text
        </button>
        {copyNote && <span className="text-xs text-slate-500">{copyNote}</span>}
      </div>
      {showImport && (
        <div className="mt-3">
          <ImportPanel examId={examId} onImported={refreshProgress} onClose={() => setShowImport(false)} />
        </div>
      )}

      <h2 className="mt-8 text-lg font-semibold">Subjects</h2>

      <form onSubmit={addSubject} className="mt-3 flex gap-2">
        <input
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          maxLength={200}
          placeholder="Add a subject, e.g. Polity"
          className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
        />
        <button
          type="submit"
          disabled={adding || !newName.trim()}
          className="shrink-0 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          Add subject
        </button>
      </form>

      <div className="mt-4 space-y-3">
        <ErrorBox message={actionError} />
        {subjects.loading && <LoadingState text="Loading subjects…" />}
        {!subjects.loading && subjects.error && <ErrorState message={subjects.error} onRetry={subjects.reload} />}
        {!subjects.loading && !subjects.error && subjects.data?.length === 0 && (
          <EmptyState title="No subjects yet" hint="Add your first subject above, then open it to add topics." />
        )}
        {!subjects.loading &&
          !subjects.error &&
          subjects.data?.map((subject, index) => (
            <SubjectCard
              key={subject.id}
              subject={subject}
              onChanged={refreshProgress}
              onDelete={() => setToDelete(subject)}
              move={{ onMove: (d) => moveSubject(index, d), isFirst: index === 0, isLast: index === subjects.data.length - 1 }}
            />
          ))}
      </div>

      {toDelete && (
        <ConfirmDialog
          title={`Delete "${toDelete.name}"?`}
          message="This also deletes all its topics. You can't undo this."
          busy={deleting}
          onConfirm={confirmDelete}
          onCancel={() => setToDelete(null)}
        />
      )}
    </div>
  )
}
