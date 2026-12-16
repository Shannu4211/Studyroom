import { useCallback, useState } from 'react'
import { errorMessage } from '../api/client'
import { syllabusApi } from '../api/syllabus'
import { useFetch } from '../hooks/useFetch'
import { formatDay } from '../utils/dates'
import { ErrorBox } from './AuthLayout'

// "The official syllabus changed" (update #22), shown on an exam added from the library when the
// library has a newer version. You tick the changes you want; nothing changes until you click Apply.
// "Keep mine" applies nothing and hides the notice.
// Props: examId, onDone() = reload the page's data after applying or dismissing.
export default function LibraryUpdatePanel({ examId, onDone }) {
  const fetcher = useCallback(() => syllabusApi.libraryUpdate(examId), [examId])
  const { data, loading, error } = useFetch(fetcher)
  // Which items are ticked, by a key per item. New and renamed topics start ticked; removals don't,
  // because removing is the one change you can't undo.
  const [unticked, setUnticked] = useState(() => new Set())
  const [ticked, setTicked] = useState(() => new Set())
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')

  if (loading || error || !data?.update_available) return null

  const keyOf = (kind, item) => `${kind}|${item.subject}|${item.topic ?? item.old}`
  const isOn = (kind, item) => {
    const key = keyOf(kind, item)
    return kind === 'remove' ? ticked.has(key) : !unticked.has(key)
  }
  function toggle(kind, item) {
    const key = keyOf(kind, item)
    const change = (set) => {
      const next = new Set(set)
      if (next.has(key)) next.delete(key)
      else next.add(key)
      return next
    }
    if (kind === 'remove') setTicked(change)
    else setUnticked(change)
  }

  async function send(applyPicks) {
    setBusy(true)
    setActionError('')
    const picks = applyPicks
      ? {
          add: data.added.filter((a) => isOn('add', a)).map((a) => ({ subject: a.subject, topic: a.topic })),
          rename: data.renamed.filter((r) => isOn('rename', r)).map((r) => ({ subject: r.subject, old: r.old })),
          remove: data.removed.filter((r) => isOn('remove', r)).map((r) => ({ subject: r.subject, topic: r.topic })),
        }
      : {}
    try {
      await syllabusApi.applyLibraryUpdate(examId, picks)
      onDone()
    } catch (err) {
      setActionError(errorMessage(err))
      setBusy(false)
    }
  }

  const nothingForYou = data.added.length + data.renamed.length + data.removed.length === 0

  return (
    <section className="mt-4 rounded-2xl border border-amber-200 bg-amber-50 p-5">
      <h2 className="font-semibold text-amber-900">📢 The official syllabus has changed</h2>
      <ul className="mt-2 space-y-1 text-sm text-amber-900">
        {data.notes.map((n) => (
          <li key={n.version}>
            <span className="font-medium">{formatDay(n.date)}:</span> {n.summary}
          </li>
        ))}
      </ul>

      {nothingForYou ? (
        <p className="mt-3 text-sm text-slate-600">Your syllabus already matches these changes. Nothing to do.</p>
      ) : (
        <div className="mt-3 space-y-3 text-sm">
          <ChangeList title="New topics" kind="add" items={data.added} isOn={isOn} onToggle={toggle}
            render={(a) => <>{a.topic} <span className="text-slate-500">in {a.subject}{a.new_subject && ' (new subject)'}</span></>}
          />
          <ChangeList title="Renamed (your progress, notes and revisions stay)" kind="rename" items={data.renamed} isOn={isOn} onToggle={toggle}
            render={(r) => <>{r.old} → <span className="font-medium">{r.new}</span> <span className="text-slate-500">in {r.subject}</span></>}
          />
          <ChangeList title="Dropped from the official syllabus (tick to remove them from yours)" kind="remove" items={data.removed} isOn={isOn} onToggle={toggle}
            render={(r) => (
              <>
                {r.topic} <span className="text-slate-500">in {r.subject}</span>
                {r.status !== 'not_started' && <span className="ml-1 text-xs text-rose-700">⚠ you've studied this; its notes are kept</span>}
              </>
            )}
          />
        </div>
      )}

      <ErrorBox message={actionError} />
      <div className="mt-4 flex flex-wrap gap-2">
        {!nothingForYou && (
          <button onClick={() => send(true)} disabled={busy} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50">
            {busy ? 'Saving…' : 'Apply ticked changes'}
          </button>
        )}
        <button onClick={() => send(false)} disabled={busy} className="rounded-lg px-4 py-2 text-sm text-slate-700 ring-1 ring-slate-300 hover:bg-white disabled:opacity-50">
          {nothingForYou ? 'Got it' : 'Keep my syllabus as it is'}
        </button>
      </div>
    </section>
  )
}

// One group of changes with a tick box per item. Hidden when empty.
function ChangeList({ title, kind, items, isOn, onToggle, render }) {
  if (items.length === 0) return null
  return (
    <div>
      <p className="font-medium text-slate-700">{title}</p>
      <ul className="mt-1 space-y-1">
        {items.map((item) => (
          <li key={`${item.subject}|${item.topic ?? item.old}`}>
            <label className="flex cursor-pointer items-start gap-2">
              <input type="checkbox" checked={isOn(kind, item)} onChange={() => onToggle(kind, item)} className="mt-0.5" />
              <span>{render(item)}</span>
            </label>
          </li>
        ))}
      </ul>
    </div>
  )
}
