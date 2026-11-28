import { useCallback, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { errorMessage } from '../api/client'
import { MAX_NOTE_CHARS, notesApi } from '../api/notes'
import { syllabusApi } from '../api/syllabus'
import { ErrorBox } from '../components/AuthLayout'
import ConfirmDialog from '../components/ConfirmDialog'
import RichTextEditor from '../components/RichTextEditor'
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews'
import TagInput from '../components/TagInput'
import { useAutosave } from '../hooks/useAutosave'
import { useFetch } from '../hooks/useFetch'
import { groupByExam } from '../utils/subjects'

// Page: write one note. This file is loaded on demand (React.lazy in App.jsx) because TipTap is big.
export default function NoteEditor() {
  const { noteId } = useParams() // the :noteId part of the URL
  const fetcher = useCallback(() => notesApi.get(noteId), [noteId])
  const { data: note, loading, error, reload } = useFetch(fetcher)

  if (loading) return <LoadingState text="Loading note…" />
  if (error) {
    // A 404 comes back as "Note not found".
    return (
      <div className="space-y-4">
        <BackLink />
        <ErrorState message={error} onRetry={reload} />
      </div>
    )
  }
  if (!note) return <EmptyState title="Note not found" />

  // key={note.id}: opening a different note starts a fresh editor.
  return <EditorScreen key={note.id} note={note} />
}

function BackLink({ onClick }) {
  return (
    <Link to="/notes" onClick={onClick} className="text-sm text-indigo-600 hover:underline">
      ← All notes
    </Link>
  )
}

// Everything below only renders once the note has loaded, so these states can start from `note`.
function EditorScreen({ note }) {
  const navigate = useNavigate()

  // The form values. useState(note.title) = "start with the saved value".
  const [title, setTitle] = useState(note.title)
  const [tags, setTags] = useState(note.tags)
  const [pinned, setPinned] = useState(note.pinned)
  const [subjectId, setSubjectId] = useState(note.subject_id ?? '')
  const [topicId, setTopicId] = useState(note.topic_id ?? '')

  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [actionError, setActionError] = useState('')

  // Autosave: every change goes through queue(); the hook sends it to the server after a short pause.
  const save = useCallback((changes) => notesApi.update(note.id, changes), [note.id])
  const { status, error: saveError, queue, flush, discard } = useAutosave(save)

  // Dropdown data: all subjects, and the topics of the chosen subject.
  const subjects = useFetch(syllabusApi.listAllSubjects)
  const topicsFetcher = useCallback(
    () => (subjectId ? syllabusApi.listTopics(subjectId) : Promise.resolve([])),
    [subjectId],
  )
  const topics = useFetch(topicsFetcher)

  function changeTitle(value) {
    setTitle(value)
    if (value.trim()) queue({ title: value }) // an empty title can't be saved
  }

  function finishTitle() {
    if (!title.trim()) {
      setTitle('Untitled')
      queue({ title: 'Untitled' })
    }
  }

  function changeTags(next) {
    setTags(next)
    queue({ tags: next })
  }

  function togglePin() {
    setPinned(!pinned)
    queue({ pinned: !pinned }, { now: true })
  }

  function changeSubject(id) {
    setSubjectId(id)
    setTopicId('') // the old topic belongs to the old subject
    queue({ subject_id: id || null, topic_id: null }, { now: true })
  }

  function changeTopic(id) {
    setTopicId(id)
    queue({ topic_id: id || null }, { now: true })
  }

  // Go back to the list, but only after everything is saved (so the list shows the latest title).
  async function goBack(e) {
    e.preventDefault()
    if (await flush()) navigate('/notes')
  }

  async function deleteNote() {
    setDeleting(true)
    setActionError('')
    try {
      discard() // no point saving a note we're deleting
      await notesApi.remove(note.id)
      navigate('/notes')
    } catch (err) {
      setConfirmDelete(false)
      setDeleting(false)
      setActionError(errorMessage(err))
    }
  }

  return (
    <div>
      <div className="flex items-center justify-between gap-3">
        <BackLink onClick={goBack} />
        <SaveStatus status={status} error={saveError} onRetry={flush} />
      </div>

      <div className="mt-3 flex items-center gap-2">
        <input
          value={title}
          onChange={(e) => changeTitle(e.target.value)}
          onBlur={finishTitle}
          maxLength={200}
          aria-label="Note title"
          placeholder="Title"
          className="min-w-0 flex-1 rounded-lg border border-transparent bg-transparent px-2 py-1 text-2xl font-semibold outline-none hover:border-slate-200 focus:border-indigo-500 focus:bg-white"
        />
        <button
          onClick={togglePin}
          aria-pressed={pinned}
          title={pinned ? 'Unpin' : 'Pin to top'}
          className={`rounded-lg px-3 py-2 text-sm ${pinned ? 'bg-amber-100' : 'text-slate-500 hover:bg-slate-100'}`}
        >
          📌 {pinned ? 'Pinned' : 'Pin'}
        </button>
        <button onClick={() => setConfirmDelete(true)} className="rounded-lg px-3 py-2 text-sm text-red-600 hover:bg-red-50">
          Delete
        </button>
      </div>

      <div className="mt-3 space-y-2">
        <ErrorBox message={actionError} />
        <div className="grid gap-2 sm:grid-cols-2">
          <select
            value={subjectId}
            onChange={(e) => changeSubject(e.target.value)}
            aria-label="Subject"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500"
          >
            <option value="">No subject</option>
            {groupByExam(subjects.data ?? []).map(([examName, list]) => (
              <optgroup key={examName} label={examName}>
                {list.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
          <select
            value={topicId}
            onChange={(e) => changeTopic(e.target.value)}
            disabled={!subjectId}
            aria-label="Topic"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500 disabled:bg-slate-50 disabled:text-slate-400"
          >
            <option value="">{subjectId ? 'No topic' : 'Pick a subject first'}</option>
            {(topics.data ?? []).map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
        </div>
        {(subjects.error || topics.error) && (
          <p className="text-xs text-amber-700">Couldn&apos;t load your subjects or topics. The note itself is fine.</p>
        )}
        <TagInput tags={tags} onChange={changeTags} />
      </div>

      <div className="mt-4">
        <RichTextEditor initialHtml={note.content} maxChars={MAX_NOTE_CHARS} onChange={(html) => queue({ content: html })} />
      </div>

      {confirmDelete && (
        <ConfirmDialog
          title="Delete this note?"
          message="You can't undo this."
          busy={deleting}
          onConfirm={deleteNote}
          onCancel={() => setConfirmDelete(false)}
        />
      )}
    </div>
  )
}

function SaveStatus({ status, error, onRetry }) {
  if (status === 'error') {
    return (
      <p className="text-sm text-red-600" role="alert">
        Couldn&apos;t save: {error}{' '}
        <button onClick={onRetry} className="font-medium underline">
          Retry
        </button>
      </p>
    )
  }
  const text = { saved: 'Saved ✓', dirty: 'Unsaved changes…', saving: 'Saving…' }[status]
  return (
    <p className="text-sm text-slate-500" aria-live="polite">
      {text}
    </p>
  )
}
