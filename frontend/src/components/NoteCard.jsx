import { Link } from 'react-router-dom'
import { timeAgo } from '../utils/dates'

// One note in the list.
// Props: note, subjectName (or ''), onTogglePin(), onTagClick(tag)
export default function NoteCard({ note, subjectName, onTogglePin, onTagClick }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <div className="flex items-start gap-2">
        <Link to={`/notes/${note.id}`} className="min-w-0 flex-1">
          <h2 className="truncate font-medium text-slate-800 hover:text-indigo-700">{note.title}</h2>
          {note.excerpt ? (
            <p className="mt-1 line-clamp-2 wrap-break-word text-sm text-slate-500">{note.excerpt}</p>
          ) : (
            <p className="mt-1 text-sm italic text-slate-400">Empty note</p>
          )}
        </Link>
        <button
          onClick={onTogglePin}
          aria-label={note.pinned ? 'Unpin note' : 'Pin note'}
          title={note.pinned ? 'Unpin' : 'Pin to top'}
          className={`shrink-0 rounded-lg px-2 py-1 text-sm hover:bg-slate-100 ${note.pinned ? '' : 'opacity-30 hover:opacity-100'}`}
        >
          📌
        </button>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs">
        {subjectName && <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-slate-600">{subjectName}</span>}
        {note.tags.map((tag) => (
          <button
            key={tag}
            onClick={() => onTagClick(tag)}
            className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-indigo-700 hover:bg-indigo-100"
          >
            #{tag}
          </button>
        ))}
        <span className="ml-auto text-slate-400">{timeAgo(note.updated_at)}</span>
      </div>
    </div>
  )
}
