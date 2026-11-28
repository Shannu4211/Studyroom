import { useState } from 'react'
import { errorMessage } from '../api/client'
import { todayISO } from '../utils/dates'
import { accuracyPercent, formatPercent, numbersProblem, scorePercent } from '../utils/mockTests'
import { ErrorBox } from './AuthLayout'

const inputClass =
  'w-full rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100'
const MAX_WEAK = 10

// Add or edit a mock test. `initial` is only passed when editing.
// Props: exams and subjects (for the dropdown and the weak-subject chips), onSave(data) -> promise, onCancel()
export default function MockTestForm({ initial, exams, subjects, onSave, onCancel }) {
  // Number boxes hold text while you type ('' = empty); they become numbers when saving.
  const text = (v) => (v === null || v === undefined ? '' : String(v))
  const [form, setForm] = useState({
    name: initial?.name ?? '',
    date: initial?.date ?? todayISO(),
    exam_id: initial?.exam_id ?? '',
    total_marks: text(initial?.total_marks),
    scored_marks: text(initial?.scored_marks),
    total_questions: text(initial?.total_questions),
    attempted: text(initial?.attempted),
    correct: text(initial?.correct),
    wrong: text(initial?.wrong),
    time_taken_min: text(initial?.time_taken_min),
    notes: initial?.notes ?? '',
  })
  const [weak, setWeak] = useState(initial?.weak_subjects.map((s) => s.id) ?? [])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  // One function updates any field: set('name')(event)
  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }))

  function toggleWeak(id) {
    setWeak((list) => (list.includes(id) ? list.filter((s) => s !== id) : list.length < MAX_WEAK ? [...list, id] : list))
  }

  // Subjects of the chosen exam first (or all, when no exam is chosen).
  const shownSubjects = form.exam_id ? subjects.filter((s) => s.exam_id === form.exam_id || weak.includes(s.id)) : subjects

  const num = (v) => (v.trim() === '' ? 0 : Number(v))
  const optional = (v) => (v.trim() === '' ? null : Number(v))

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    const data = {
      name: form.name,
      date: form.date,
      exam_id: form.exam_id || null,
      total_marks: num(form.total_marks),
      scored_marks: num(form.scored_marks),
      total_questions: optional(form.total_questions),
      attempted: num(form.attempted),
      correct: num(form.correct),
      wrong: num(form.wrong),
      time_taken_min: optional(form.time_taken_min),
      weak_subject_ids: weak,
      notes: form.notes,
    }
    const problem = numbersProblem(data) // the same checks as the server, shown at once
    if (problem) return setError(problem)

    setBusy(true)
    try {
      await onSave(data)
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  const liveScore = scorePercent(form.scored_marks, form.total_marks)
  const liveAccuracy = accuracyPercent(form.correct, form.attempted)

  return (
    <form onSubmit={handleSubmit} className="space-y-4 rounded-2xl border border-indigo-200 bg-white p-5">
      <ErrorBox message={error} />

      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Test name" className="sm:col-span-2">
          <input value={form.name} onChange={set('name')} required maxLength={200} autoFocus placeholder="e.g. Vision IAS Prelims Test 12" className={inputClass} />
        </Field>
        <Field label="Date">
          <input type="date" value={form.date} onChange={set('date')} required className={inputClass} />
        </Field>
        <Field label="Exam (optional)">
          <select value={form.exam_id} onChange={set('exam_id')} className={inputClass}>
            <option value="">No exam</option>
            {exams.map((x) => (
              <option key={x.id} value={x.id}>
                {x.name}
              </option>
            ))}
          </select>
        </Field>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Field label="Total marks">
          <NumberInput value={form.total_marks} onChange={set('total_marks')} required step="any" min="0.01" />
        </Field>
        <Field label="Scored">
          <NumberInput value={form.scored_marks} onChange={set('scored_marks')} required step="any" />
        </Field>
        <Field label="Questions (optional)">
          <NumberInput value={form.total_questions} onChange={set('total_questions')} min="1" max="1000" />
        </Field>
        <Field label="Time (min, optional)">
          <NumberInput value={form.time_taken_min} onChange={set('time_taken_min')} min="1" max="600" />
        </Field>
        <Field label="Attempted">
          <NumberInput value={form.attempted} onChange={set('attempted')} required min="0" max="1000" />
        </Field>
        <Field label="Correct">
          <NumberInput value={form.correct} onChange={set('correct')} required min="0" max="1000" />
        </Field>
        <Field label="Wrong">
          <NumberInput value={form.wrong} onChange={set('wrong')} required min="0" max="1000" />
        </Field>
        <div className="rounded-lg bg-slate-50 px-3 py-2 text-sm">
          <p className="text-slate-500">Live</p>
          <p>
            Score <span className="font-semibold">{formatPercent(liveScore)}</span>
          </p>
          <p>
            Accuracy <span className="font-semibold">{formatPercent(liveAccuracy)}</span>
          </p>
        </div>
      </div>
      <p className="-mt-2 text-xs text-slate-500">Scored marks can be negative (negative marking).</p>

      <div>
        <span className="mb-1 block text-sm font-medium text-slate-700">
          Weak subjects in this test <span className="font-normal text-slate-400">(tap to select, up to {MAX_WEAK})</span>
        </span>
        {shownSubjects.length === 0 ? (
          <p className="text-sm text-slate-500">Add subjects in the Syllabus page to mark weak ones here.</p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {shownSubjects.map((s) => {
              const on = weak.includes(s.id)
              return (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => toggleWeak(s.id)}
                  aria-pressed={on}
                  className={`rounded-full px-3 py-1 text-sm ${on ? 'bg-rose-100 text-rose-800 ring-1 ring-rose-300' : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50'}`}
                >
                  {on ? '✓ ' : ''}
                  {s.name}
                </button>
              )
            })}
          </div>
        )}
      </div>

      <Field label="Notes (optional)">
        <textarea value={form.notes} onChange={set('notes')} maxLength={2000} rows={3} placeholder="What went wrong? What to revise?" className={inputClass} />
      </Field>

      <div className="flex justify-end gap-2">
        <button type="button" onClick={onCancel} className="rounded-lg px-4 py-2 text-sm text-slate-600 hover:bg-slate-100">
          Cancel
        </button>
        <button type="submit" disabled={busy} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60">
          {busy ? 'Saving…' : initial ? 'Save' : 'Add test'}
        </button>
      </div>
    </form>
  )
}

function Field({ label, className = '', children }) {
  return (
    <label className={`block ${className}`}>
      <span className="mb-1 block text-sm font-medium text-slate-700">{label}</span>
      {children}
    </label>
  )
}

function NumberInput(props) {
  return <input type="number" inputMode="decimal" className={inputClass} {...props} />
}
