import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import { errorMessage } from '../api/client'
import { syllabusApi } from '../api/syllabus'
import { useFetch } from '../hooks/useFetch'
import { todayISO } from '../utils/dates'
import { PRIORITIES, priorityInfo, wantsHighHint } from '../utils/priority'
import { topicRevisionChip } from '../utils/revision'
import { moveItem } from '../utils/subjects'
import MoveButtons from './MoveButtons'
import { ErrorBox } from './AuthLayout'
import { EmptyState, ErrorState, LoadingState } from './StateViews'

const REVISION_CHIP_STYLE = {
  due: 'bg-amber-100 text-amber-800 hover:bg-amber-200',
  later: 'bg-slate-100 text-slate-600 hover:bg-slate-200',
  done: 'bg-emerald-50 text-emerald-700 hover:bg-emerald-100',
}

const STATUSES = [
  { value: 'not_started', label: 'Not started', style: 'bg-slate-100 text-slate-600' },
  { value: 'in_progress', label: 'In progress', style: 'bg-amber-100 text-amber-800' },
  { value: 'done', label: 'Done', style: 'bg-emerald-100 text-emerald-800' },
]

// The topics inside one subject.
// Props: subjectId, onChanged() which tells the parent to refresh the progress bars,
// materials (optional): { topic name: [{ title, url }] } free study links shown with each topic,
// and highOnly (optional): true = show only the High-priority topics.
export default function TopicList({ subjectId, materials, highOnly = false, onChanged }) {
  // useCallback keeps `fetcher` the same between renders, so useFetch doesn't reload in a loop.
  const fetcher = useCallback(() => syllabusApi.listTopics(subjectId), [subjectId])
  const { data: topics, setData: setTopics, loading, error, reload } = useFetch(fetcher)

  const [newName, setNewName] = useState('')
  const [adding, setAdding] = useState(false)
  const [actionError, setActionError] = useState('')

  async function addTopic(e) {
    e.preventDefault()
    if (!newName.trim()) return
    setAdding(true)
    setActionError('')
    try {
      const topic = await syllabusApi.createTopic(subjectId, newName)
      setTopics((list) => [...list, topic]) // add to the list we already have
      setNewName('')
      onChanged()
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setAdding(false)
    }
  }

  // Replace one topic in the list with its updated version.
  const replaceTopic = (updated) => setTopics((list) => list.map((t) => (t.id === updated.id ? updated : t)))

  async function changeStatus(topic, status) {
    setActionError('')
    try {
      // `today` lets the server schedule the first revision on the right day when a topic becomes "done".
      replaceTopic(await syllabusApi.updateTopic(topic.id, { status, today: todayISO() }))
      onChanged() // progress % may have changed
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  async function changePriority(topic, priority) {
    setActionError('')
    try {
      replaceTopic(await syllabusApi.updateTopic(topic.id, { priority }))
      onChanged() // the readiness score weighs topics by priority
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  async function renameTopic(topic, name) {
    replaceTopic(await syllabusApi.updateTopic(topic.id, { name }))
  }

  async function removeTopic(topic) {
    setActionError('')
    try {
      await syllabusApi.deleteTopic(topic.id)
      setTopics((list) => list.filter((t) => t.id !== topic.id))
      onChanged()
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  // ▲ ▼ on a topic: show the new order at once, then save it (reload if saving fails).
  async function moveTopic(index, direction) {
    const next = moveItem(topics, index, direction)
    if (next === topics) return
    setTopics(next)
    try {
      await syllabusApi.reorderTopics(subjectId, next.map((t) => t.id))
    } catch (err) {
      setActionError(errorMessage(err))
      reload(true)
    }
  }

  if (loading) return <LoadingState text="Loading topics…" />
  if (error) return <ErrorState message={error} onRetry={reload} />

  // With the "High priority only" filter on, the other topics are just hidden (not deleted).
  const shown = highOnly ? topics.filter((t) => t.priority === 'high') : topics

  return (
    <div>
      <ErrorBox message={actionError} />

      {topics.length === 0 ? (
        <EmptyState title="No topics yet" hint="Add the first topic below." />
      ) : shown.length === 0 ? (
        <EmptyState title="No High-priority topics here" hint="Turn off the filter to see all topics." />
      ) : (
        <ul className="divide-y divide-slate-100">
          {shown.map((topic, index) => (
            <TopicRow
              key={topic.id}
              topic={topic}
              links={materials?.[topic.name]}
              onStatus={(status) => changeStatus(topic, status)}
              onPriority={(priority) => changePriority(topic, priority)}
              onRename={(name) => renameTopic(topic, name)}
              onDelete={() => removeTopic(topic)}
              // Moving is turned off while filtering: "up" would be unclear with topics hidden.
              move={highOnly ? null : { onMove: (d) => moveTopic(index, d), isFirst: index === 0, isLast: index === topics.length - 1 }}
            />
          ))}
        </ul>
      )}

      <form onSubmit={addTopic} className="mt-3 flex gap-2">
        <input
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          maxLength={200}
          placeholder="Add a topic…"
          className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
        />
        <button
          type="submit"
          disabled={adding || !newName.trim()}
          className="shrink-0 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          Add
        </button>
      </form>
    </div>
  )
}

function TopicRow({ topic, links, onStatus, onPriority, onRename, onDelete, move }) {
  const [editing, setEditing] = useState(false)
  const [showLinks, setShowLinks] = useState(false) // is the study-material list open?
  const [name, setName] = useState(topic.name)
  const current = STATUSES.find((s) => s.value === topic.status)
  const revision = topicRevisionChip(topic, todayISO()) // e.g. "🔁 Revise 12 Mar", or null

  async function save(e) {
    e.preventDefault()
    if (name.trim() && name.trim() !== topic.name) {
      try {
        await onRename(name)
      } catch {
        setName(topic.name) // rename failed: put the old name back
      }
    }
    setEditing(false)
  }

  return (
    <li className="flex flex-wrap items-center gap-2 py-2">
      {editing ? (
        <form onSubmit={save} className="flex min-w-0 flex-1 gap-2">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={200}
            autoFocus
            className="min-w-0 flex-1 rounded-lg border border-slate-300 px-2 py-1 text-sm outline-none focus:border-indigo-500"
          />
          <button type="submit" className="text-sm font-medium text-indigo-600">
            Save
          </button>
          <button
            type="button"
            onClick={() => {
              setName(topic.name)
              setEditing(false)
            }}
            className="text-sm text-slate-500"
          >
            Cancel
          </button>
        </form>
      ) : (
        <>
          {move && <MoveButtons {...move} label={topic.name} />}
          <span className={`min-w-0 flex-1 wrap-break-word text-sm ${topic.status === 'done' ? 'text-slate-400 line-through' : ''}`}>
            {topic.name}
          </span>
          {/* When this topic is due for revision. Click to open the Revision page. */}
          {revision && (
            <Link
              to="/revision"
              title="Open the revision planner"
              className={`rounded-full px-2 py-0.5 text-xs ${REVISION_CHIP_STYLE[revision.tone]}`}
            >
              {revision.text}
            </Link>
          )}
          {/* Free official chapters for this topic (library exams). Click to show / hide them. */}
          {links?.length > 0 && (
            <button
              onClick={() => setShowLinks(!showLinks)}
              title="Free study material for this topic"
              aria-expanded={showLinks}
              className="rounded-full bg-emerald-50 px-2 py-0.5 text-xs text-emerald-700 hover:bg-emerald-100"
            >
              📗 {links.length}
            </button>
          )}
          {/* How many of your PYQs are about this topic. Many PYQs but not High? Offer to make it High. */}
          {topic.pyq_count > 0 && (
            <span title="Previous year questions you logged on this topic" className="rounded-full bg-violet-50 px-2 py-0.5 text-xs text-violet-700">
              🎯 {topic.pyq_count} PYQ{topic.pyq_count === 1 ? '' : 's'}
            </span>
          )}
          {wantsHighHint(topic) && (
            <button
              onClick={() => onPriority('high')}
              title="You logged many PYQs on this topic: it comes up often"
              className="rounded-full px-2 py-0.5 text-xs text-rose-700 underline decoration-dotted hover:bg-rose-50"
            >
              make High?
            </button>
          )}
          {/* How many notes are linked to this topic. Click to see them. */}
          {topic.notes_count > 0 && (
            <Link
              to={`/notes?topic_id=${topic.id}`}
              title="Open the notes for this topic"
              className="rounded-full bg-indigo-50 px-2 py-0.5 text-xs text-indigo-700 hover:bg-indigo-100"
            >
              📝 {topic.notes_count}
            </Link>
          )}
          <PrioritySelect topic={topic} onChange={onPriority} />
          {/* Quick status change straight from the list */}
          <select
            value={topic.status}
            onChange={(e) => onStatus(e.target.value)}
            aria-label={`Status of ${topic.name}`}
            className={`rounded-full border-0 px-3 py-1 text-xs font-medium outline-none ${current.style}`}
          >
            {STATUSES.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
          <button onClick={() => setEditing(true)} className="rounded px-1.5 py-1 text-xs text-slate-500 hover:bg-slate-100">
            Edit
          </button>
          <button
            onClick={onDelete}
            aria-label={`Delete ${topic.name}`}
            className="rounded px-1.5 py-1 text-xs text-red-600 hover:bg-red-50"
          >
            ✕
          </button>
        </>
      )}
      {/* basis-full: this list takes a whole line of its own, under the topic row */}
      {showLinks && !editing && (
        <div className="basis-full space-y-1 pl-8">
          {links.map((m) => (
            <a key={m.url} href={m.url} target="_blank" rel="noreferrer" className="block text-xs text-emerald-700 hover:underline">
              {m.title} ↗
            </a>
          ))}
        </div>
      )}
    </li>
  )
}

// The High / Medium / Low tag, which is also a dropdown to change it.
// A suggestion from the exam library has a dashed border; once you pick one yourself it turns solid.
function PrioritySelect({ topic, onChange }) {
  const current = priorityInfo(topic.priority)
  const tip = topic.priority_suggested
    ? 'Suggested from past papers. Pick one to set your own.'
    : 'Priority: how important this topic is for the exam'
  return (
    <select
      value={topic.priority ?? ''}
      onChange={(e) => onChange(e.target.value)}
      aria-label={`Priority of ${topic.name}`}
      title={tip}
      className={`rounded-full px-2 py-1 text-xs font-medium outline-none ${
        current ? current.style : 'bg-transparent text-slate-400'
      } ${topic.priority_suggested ? 'border border-dashed border-current' : 'border-0'}`}
    >
      {/* No priority yet: a placeholder that can't be picked again once a real one is chosen */}
      {!current && (
        <option value="" disabled>
          Priority
        </option>
      )}
      {PRIORITIES.map((p) => (
        <option key={p.value} value={p.value}>
          {p.icon} {p.label}
          {topic.priority_suggested && p.value === topic.priority ? ' (suggested)' : ''}
        </option>
      ))}
    </select>
  )
}
