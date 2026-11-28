import { useState } from 'react'
import { errorMessage } from '../api/client'
import { formatShort } from '../utils/dates'
import { PRIORITIES } from '../utils/tasks'
import { ErrorBox } from './AuthLayout'

// One task in a list: a checkbox, the title, a priority badge, edit and delete.
// Props:
//   task        - from the API
//   showDate    - show the task's date (used in the "Overdue" list)
//   onToggle()  - the checkbox was clicked
//   onUpdate(changes) - save edited fields. Must return a promise that fails if saving fails.
//   onDelete()
export default function TaskItem({ task, showDate = false, onToggle, onUpdate, onDelete }) {
  const [editing, setEditing] = useState(false)
  const [error, setError] = useState('')
  const priority = PRIORITIES.find((p) => p.value === task.priority)

  async function unlinkTopic() {
    setError('')
    try {
      await onUpdate({ topic_id: null })
    } catch (err) {
      setError(errorMessage(err))
    }
  }

  if (editing) {
    return (
      <li className="py-3">
        <EditForm
          task={task}
          onCancel={() => setEditing(false)}
          onSave={async (changes) => {
            if (Object.keys(changes).length > 0) await onUpdate(changes)
            setEditing(false)
          }}
        />
      </li>
    )
  }

  return (
    <li className="py-2.5">
      <ErrorBox message={error} />
      <div className="flex items-start gap-3">
        <input
          type="checkbox"
          checked={task.done}
          onChange={onToggle}
          aria-label={`Mark "${task.title}" as ${task.done ? 'not done' : 'done'}`}
          className="mt-0.5 h-5 w-5 shrink-0 cursor-pointer accent-indigo-600"
        />
        <div className="min-w-0 flex-1">
          <p className={`wrap-break-word ${task.done ? 'text-slate-400 line-through' : ''}`}>{task.title}</p>
          <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs">
            <span className={`rounded-full px-2 py-0.5 ${priority.style}`}>{priority.label}</span>
            {showDate && <span className="rounded-full bg-slate-100 px-2 py-0.5 text-slate-600">{formatShort(task.date)}</span>}
            {task.topic_name && (
              <span className="flex items-center gap-1 rounded-full bg-indigo-50 px-2 py-0.5 text-indigo-700">
                📚 {task.topic_name}
                <button onClick={unlinkTopic} aria-label="Unlink topic" title="Unlink topic" className="text-indigo-400 hover:text-indigo-700">
                  ✕
                </button>
              </span>
            )}
          </div>
        </div>
        <button onClick={() => setEditing(true)} className="rounded px-1.5 py-1 text-xs text-slate-500 hover:bg-slate-100">
          Edit
        </button>
        <button onClick={onDelete} aria-label={`Delete ${task.title}`} className="rounded px-1.5 py-1 text-xs text-red-600 hover:bg-red-50">
          ✕
        </button>
      </div>
    </li>
  )
}

// Edit the title, day and priority of a task.
function EditForm({ task, onSave, onCancel }) {
  const [title, setTitle] = useState(task.title)
  const [date, setDate] = useState(task.date)
  const [priority, setPriority] = useState(task.priority)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(e) {
    e.preventDefault()
    // Only send what actually changed.
    const changes = {}
    if (title.trim() !== task.title) changes.title = title
    if (date && date !== task.date) changes.date = date
    if (priority !== task.priority) changes.priority = priority

    setBusy(true)
    setError('')
    try {
      await onSave(changes)
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-3">
      <ErrorBox message={error} />
      <input
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        required
        maxLength={200}
        autoFocus
        aria-label="Task title"
        className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
      />
      <div className="mt-2 flex flex-wrap gap-2">
        <input
          type="date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
          required
          aria-label="Day"
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500"
        />
        <select
          value={priority}
          onChange={(e) => setPriority(e.target.value)}
          aria-label="Priority"
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500"
        >
          {PRIORITIES.map((p) => (
            <option key={p.value} value={p.value}>
              {p.label} priority
            </option>
          ))}
        </select>
        <div className="ml-auto flex gap-2">
          <button type="button" onClick={onCancel} className="rounded-lg px-3 py-2 text-sm text-slate-600 hover:bg-slate-100">
            Cancel
          </button>
          <button
            type="submit"
            disabled={busy}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {busy ? 'Saving…' : 'Save'}
          </button>
        </div>
      </div>
    </form>
  )
}
