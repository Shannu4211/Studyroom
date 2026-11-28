import { useState } from 'react'
import { errorMessage } from '../api/client'
import { RESOURCE_TYPES } from '../utils/categories'
import { guessType, isWebLink } from '../utils/links'
import { ErrorBox } from './AuthLayout'
import SubjectTopicPicker from './SubjectTopicPicker'
import TagInput from './TagInput'

const inputClass =
  'w-full rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100'

// Add or edit a resource. `initial` is only passed when editing.
// onSave(data) must return a promise; if it fails, the error is shown here.
export default function ResourceForm({ initial, submitLabel, onSave, onCancel }) {
  const [title, setTitle] = useState(initial?.title ?? '')
  const [url, setUrl] = useState(initial?.url ?? '')
  const [type, setType] = useState(initial?.type ?? 'website')
  // Once the user picks a type, we stop guessing it from the link.
  const [typeChosen, setTypeChosen] = useState(Boolean(initial))
  const [note, setNote] = useState(initial?.note ?? '')
  const [link, setLink] = useState({ subjectId: initial?.subject_id ?? '', topicId: initial?.topic_id ?? '' })
  const [tags, setTags] = useState(initial?.tags ?? [])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  function changeUrl(value) {
    setUrl(value)
    if (!typeChosen) {
      const guess = guessType(value) // e.g. a YouTube link -> "video"
      if (guess) setType(guess)
    }
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    // The same checks the server does, so the user sees the problem at once.
    if (url.trim() && !isWebLink(url)) return setError('A link must start with http:// or https://')
    if (!url.trim() && type !== 'book') return setError('Add a link (only a book can be saved without one).')

    setBusy(true)
    try {
      await onSave({
        title,
        url: url.trim() || null,
        type,
        note: note.trim() || null,
        subject_id: link.subjectId || null,
        topic_id: link.topicId || null,
        tags,
      })
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3 rounded-2xl border border-indigo-200 bg-white p-5">
      <ErrorBox message={error} />
      <label className="block">
        <span className="mb-1 block text-sm font-medium text-slate-700">Title</span>
        <input value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={200} autoFocus placeholder="e.g. Laxmikanth – Chapter 3 lecture" className={inputClass} />
      </label>

      <div className="grid gap-3 sm:grid-cols-[1fr_auto]">
        <label className="block">
          <span className="mb-1 block text-sm font-medium text-slate-700">Link {type === 'book' && <span className="font-normal text-slate-400">(optional for a book)</span>}</span>
          <input
            type="url"
            inputMode="url"
            value={url}
            onChange={(e) => changeUrl(e.target.value)}
            maxLength={2000}
            placeholder="https://…"
            className={inputClass}
          />
        </label>
        <label className="block">
          <span className="mb-1 block text-sm font-medium text-slate-700">Type</span>
          <select
            value={type}
            onChange={(e) => {
              setType(e.target.value)
              setTypeChosen(true)
            }}
            className={inputClass}
          >
            {RESOURCE_TYPES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.icon} {t.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <label className="block">
        <span className="mb-1 block text-sm font-medium text-slate-700">Note <span className="font-normal text-slate-400">(optional)</span></span>
        <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} placeholder="e.g. Chapters 1–5, or watch 12:30–40:00" className={inputClass} />
      </label>

      <div>
        <span className="mb-1 block text-sm font-medium text-slate-700">Subject / topic <span className="font-normal text-slate-400">(optional)</span></span>
        <SubjectTopicPicker subjectId={link.subjectId} topicId={link.topicId} onChange={setLink} />
      </div>

      <div>
        <span className="mb-1 block text-sm font-medium text-slate-700">Tags</span>
        <TagInput tags={tags} onChange={setTags} />
      </div>

      <div className="flex justify-end gap-2 pt-1">
        <button type="button" onClick={onCancel} className="rounded-lg px-4 py-2 text-sm text-slate-600 hover:bg-slate-100">
          Cancel
        </button>
        <button type="submit" disabled={busy} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60">
          {busy ? 'Saving…' : submitLabel}
        </button>
      </div>
    </form>
  )
}
