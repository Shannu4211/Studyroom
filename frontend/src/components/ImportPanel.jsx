import { useState } from 'react'
import { errorMessage } from '../api/client'
import { syllabusApi } from '../api/syllabus'
import { ErrorBox } from './AuthLayout'

const EXAMPLE = `# Polity
Preamble
Fundamental Rights
# History
Harappan civilisation`

// Paste a list of subjects and topics to add them to an exam in one go.
// Props: examId, onImported() (refresh the page), onClose()
export default function ImportPanel({ examId, onImported, onClose }) {
  const [text, setText] = useState('')
  const [preview, setPreview] = useState(null) // what Import would do, from the server
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [done, setDone] = useState('')

  async function run(onlyPreview) {
    setBusy(true)
    setError('')
    setDone('')
    try {
      const result = await syllabusApi.importText(examId, text, onlyPreview)
      if (onlyPreview) {
        setPreview(result)
      } else {
        setPreview(null)
        setText('')
        setDone(`Added ${result.topics_created} topics${result.subjects_created ? ` and ${result.subjects_created} new subjects` : ''}.`)
        onImported()
      }
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="space-y-3 rounded-2xl border border-indigo-200 bg-white p-5">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h2 className="font-medium">Import topics</h2>
          <p className="mt-1 text-xs text-slate-500">
            One item per line. A line starting with <code className="rounded bg-slate-100 px-1">#</code> is a subject; the lines under it are its topics.
            Bullets and numbers are removed. Topics that already exist are skipped.
          </p>
        </div>
        <button onClick={onClose} className="rounded-lg px-2 py-1 text-sm text-slate-500 hover:bg-slate-100">
          Close
        </button>
      </div>
      <ErrorBox message={error} />
      {done && <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">✓ {done}</p>}
      <textarea
        value={text}
        onChange={(e) => {
          setText(e.target.value)
          setPreview(null) // the old preview no longer matches the text
        }}
        rows={8}
        maxLength={50000}
        placeholder={EXAMPLE}
        aria-label="Subjects and topics to import"
        className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 font-mono text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
      />
      {preview && (
        <p className="rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700">
          This will add <b>{preview.topics_created}</b> topics
          {preview.subjects_created > 0 && <> and <b>{preview.subjects_created}</b> new subjects</>}
          {preview.topics_skipped > 0 && <> ({preview.topics_skipped} already exist and will be skipped)</>}.
        </p>
      )}
      <div className="flex justify-end gap-2">
        <button
          onClick={() => run(true)}
          disabled={busy || !text.trim()}
          className="rounded-lg px-4 py-2 text-sm text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50 disabled:opacity-50"
        >
          Preview
        </button>
        <button
          onClick={() => run(false)}
          disabled={busy || !text.trim()}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {busy ? 'Working…' : 'Import'}
        </button>
      </div>
    </section>
  )
}
