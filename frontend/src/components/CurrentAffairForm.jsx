import { useState } from 'react'
import { errorMessage } from '../api/client'
import { MAX_SUMMARY_CHARS } from '../api/currentAffairs'
import { CA_CATEGORIES } from '../utils/categories'
import { todayISO } from '../utils/dates'
import { isWebLink } from '../utils/links'
import { ErrorBox } from './AuthLayout'
import SubjectTopicPicker from './SubjectTopicPicker'
import TagInput from './TagInput'

const inputClass =
  'w-full rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100'

// Add or edit a current-affairs entry. `initial` is only passed when editing.
// When ADDING, the form stays open after saving and keeps the date and category,
// so you can add several news items of the same day quickly.
export default function CurrentAffairForm({ initial, onSave, onClose }) {
  const editing = Boolean(initial)
  const [date, setDate] = useState(initial?.date ?? todayISO())
  const [title, setTitle] = useState(initial?.title ?? '')
  const [category, setCategory] = useState(initial?.category ?? 'polity')
  const [summary, setSummary] = useState(initial?.summary ?? '')
  const [sourceUrl, setSourceUrl] = useState(initial?.source_url ?? '')
  const [link, setLink] = useState({ subjectId: initial?.subject_id ?? '', topicId: initial?.linked_topic_id ?? '' })
  const [tags, setTags] = useState(initial?.tags ?? [])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [savedCount, setSavedCount] = useState(0) // how many were added while the form stayed open

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    if (sourceUrl.trim() && !isWebLink(sourceUrl)) return setError('The source link must start with http:// or https://')

    setBusy(true)
    try {
      await onSave({
        date,
        title,
        category,
        summary,
        source_url: sourceUrl.trim() || null,
        linked_topic_id: link.topicId || null, // only a topic is linked; the subject just helps you find it
        tags,
      })
      if (!editing) {
        // Ready for the next one: keep the date and category.
        setTitle('')
        setSummary('')
        setSourceUrl('')
        setTags([])
        setLink({ subjectId: link.subjectId, topicId: '' })
        setSavedCount((n) => n + 1)
      }
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3 rounded-2xl border border-indigo-200 bg-white p-5">
      <ErrorBox message={error} />
      {savedCount > 0 && (
        <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800" role="status">
          ✓ Saved {savedCount === 1 ? 'the entry' : `${savedCount} entries`}. Add another, or close the form.
        </p>
      )}

      <div className="grid gap-3 sm:grid-cols-2">
        <label className="block">
          <span className="mb-1 block text-sm font-medium text-slate-700">Date of the news</span>
          <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required className={inputClass} />
        </label>
        <label className="block">
          <span className="mb-1 block text-sm font-medium text-slate-700">Category</span>
          <select value={category} onChange={(e) => setCategory(e.target.value)} className={inputClass}>
            {CA_CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <label className="block">
        <span className="mb-1 block text-sm font-medium text-slate-700">Headline</span>
        <input value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={200} autoFocus placeholder="e.g. RBI keeps repo rate at 6.5%" className={inputClass} />
      </label>

      <label className="block">
        <span className="mb-1 flex justify-between text-sm font-medium text-slate-700">
          <span>Summary <span className="font-normal text-slate-400">(optional)</span></span>
          <span className="font-normal text-slate-400">
            {summary.length}/{MAX_SUMMARY_CHARS}
          </span>
        </span>
        <textarea
          value={summary}
          onChange={(e) => setSummary(e.target.value)}
          maxLength={MAX_SUMMARY_CHARS}
          rows={4}
          placeholder="The key points in your own words. Why does it matter for the exam?"
          className={inputClass}
        />
      </label>

      <label className="block">
        <span className="mb-1 block text-sm font-medium text-slate-700">Source link <span className="font-normal text-slate-400">(optional)</span></span>
        <input type="url" inputMode="url" value={sourceUrl} onChange={(e) => setSourceUrl(e.target.value)} maxLength={2000} placeholder="https://pib.gov.in/…" className={inputClass} />
      </label>

      <div>
        <span className="mb-1 block text-sm font-medium text-slate-700">Link to a syllabus topic <span className="font-normal text-slate-400">(optional)</span></span>
        <SubjectTopicPicker subjectId={link.subjectId} topicId={link.topicId} onChange={setLink} noSubjectLabel="Choose a subject…" />
        {link.subjectId && !link.topicId && <p className="mt-1 text-xs text-slate-500">Pick a topic to link this entry.</p>}
      </div>

      <div>
        <span className="mb-1 block text-sm font-medium text-slate-700">Tags</span>
        <TagInput tags={tags} onChange={setTags} />
      </div>

      <div className="flex justify-end gap-2 pt-1">
        <button type="button" onClick={onClose} className="rounded-lg px-4 py-2 text-sm text-slate-600 hover:bg-slate-100">
          {editing || savedCount === 0 ? 'Cancel' : 'Close'}
        </button>
        <button type="submit" disabled={busy} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60">
          {busy ? 'Saving…' : editing ? 'Save' : 'Add entry'}
        </button>
      </div>
    </form>
  )
}
