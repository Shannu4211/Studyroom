import { useState } from 'react'
import { errorMessage } from '../api/client'
import { syllabusApi } from '../api/syllabus'
import { ErrorBox } from './AuthLayout'
import ProgressBar from './ProgressBar'
import MoveButtons from './MoveButtons'
import TopicList from './TopicList'

// One subject. Click the header to open / close its topics.
// Props:
//   subject   - { id, name, progress, ... } from the API
//   onChanged - tell the parent to reload the subjects (so progress % updates)
//   onDelete  - ask the parent to show the "are you sure?" popup
//   move      - { onMove, isFirst, isLast } for the ▲ ▼ buttons (optional)
//   materials - { topic name: [{ title, url }] } free study links (optional, library exams only)
//   highOnly  - true = show only High-priority topics (the filter on the exam page)
export default function SubjectCard({ subject, materials, highOnly = false, onChanged, onDelete, move }) {
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState(false)
  const [name, setName] = useState(subject.name)
  const [error, setError] = useState('')

  async function rename(e) {
    e.preventDefault()
    setError('')
    if (!name.trim() || name.trim() === subject.name) {
      setName(subject.name)
      setEditing(false)
      return
    }
    try {
      await syllabusApi.updateSubject(subject.id, name)
      setEditing(false)
      onChanged()
    } catch (err) {
      setError(errorMessage(err))
    }
  }

  return (
    <div className="rounded-2xl border border-slate-200 bg-white">
      <div className="p-4">
        <ErrorBox message={error} />
        <div className="flex items-start gap-2">
          {editing ? (
            <form onSubmit={rename} className="flex min-w-0 flex-1 flex-wrap gap-2">
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                maxLength={200}
                autoFocus
                className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-1.5 outline-none focus:border-indigo-500"
              />
              <button type="submit" className="text-sm font-medium text-indigo-600">
                Save
              </button>
              <button
                type="button"
                onClick={() => {
                  setName(subject.name)
                  setEditing(false)
                }}
                className="text-sm text-slate-500"
              >
                Cancel
              </button>
            </form>
          ) : (
            <>
              {move && <MoveButtons {...move} label={subject.name} />}
              <button
                onClick={() => setOpen(!open)}
                aria-expanded={open}
                className="flex min-w-0 flex-1 items-center gap-2 text-left"
              >
                <span className="text-slate-400">{open ? '▾' : '▸'}</span>
                <span className="truncate font-medium">{subject.name}</span>
              </button>
              <button onClick={() => setEditing(true)} className="rounded-lg px-2 py-1 text-sm text-slate-500 hover:bg-slate-100">
                Rename
              </button>
              <button onClick={onDelete} className="rounded-lg px-2 py-1 text-sm text-red-600 hover:bg-red-50">
                Delete
              </button>
            </>
          )}
        </div>
        <div className="mt-3">
          <ProgressBar progress={subject.progress} />
        </div>
      </div>

      {/* Topics are only loaded once the card is opened (saves requests). */}
      {open && (
        <div className="border-t border-slate-100 px-4 py-3">
          <TopicList subjectId={subject.id} materials={materials} highOnly={highOnly} onChanged={onChanged} />
        </div>
      )}
    </div>
  )
}
