import { useState } from 'react'
import { errorMessage } from '../api/client'
import { PRIORITIES } from '../utils/tasks'
import { ErrorBox } from './AuthLayout'
import TopicPicker from './TopicPicker'

// The "add a task" form on the Day view.
// Props: date (the day the new task goes to), onAdd({ title, priority, topic_id }) -> promise
export default function AddTaskForm({ date, onAdd }) {
  const [title, setTitle] = useState('')
  const [priority, setPriority] = useState('medium')
  const [topicId, setTopicId] = useState('')
  const [showTopic, setShowTopic] = useState(false) // is the optional topic picker open?
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(e) {
    e.preventDefault()
    if (!title.trim()) return
    setBusy(true)
    setError('')
    try {
      await onAdd({ title, date, priority, topic_id: topicId || null })
      setTitle('') // ready for the next task. Priority and topic stay, handy for several tasks in a row.
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-2xl border border-slate-200 bg-white p-4">
      <ErrorBox message={error} />
      <div className="flex flex-col gap-2 sm:flex-row">
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          maxLength={200}
          placeholder="Add a task for this day…"
          aria-label="New task"
          className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
        />
        <div className="flex gap-2">
          <select
            value={priority}
            onChange={(e) => setPriority(e.target.value)}
            aria-label="Priority"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500"
          >
            {PRIORITIES.map((p) => (
              <option key={p.value} value={p.value}>
                {p.label}
              </option>
            ))}
          </select>
          <button
            type="submit"
            disabled={busy || !title.trim()}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            Add
          </button>
        </div>
      </div>

      <div className="mt-3">
        {showTopic ? (
          <div>
            <TopicPicker value={topicId} onChange={setTopicId} />
            <button
              type="button"
              onClick={() => {
                setShowTopic(false)
                setTopicId('')
              }}
              className="mt-2 text-xs text-slate-500 hover:underline"
            >
              Don&apos;t link a topic
            </button>
          </div>
        ) : (
          <button type="button" onClick={() => setShowTopic(true)} className="text-sm text-indigo-600 hover:underline">
            + Link a syllabus topic (optional)
          </button>
        )}
      </div>
    </form>
  )
}
