import { useState } from 'react'
import { categoryInfo } from '../utils/categories'
import { displayHost } from '../utils/links'

// One current-affairs entry.
// Props: entry, onEdit(), onDelete(), onTagClick(tag), onCategoryClick(category)
export default function CurrentAffairCard({ entry, onEdit, onDelete, onTagClick, onCategoryClick }) {
  const [expanded, setExpanded] = useState(false)
  const category = categoryInfo(entry.category)
  // Long summaries show 3 lines first, with a "Show more" button.
  const isLong = entry.summary.length > 220 || entry.summary.split('\n').length > 3

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1">
          <button onClick={() => onCategoryClick(entry.category)} className={`rounded-full px-2.5 py-0.5 text-xs ${category.style}`} title="Show only this category">
            {category.label}
          </button>
          <h3 className="mt-1.5 wrap-break-word font-medium text-slate-800">{entry.title}</h3>
        </div>
        <div className="flex shrink-0 gap-1">
          <button onClick={onEdit} className="rounded-lg px-2 py-1 text-sm text-slate-500 hover:bg-slate-100">
            Edit
          </button>
          <button onClick={onDelete} aria-label={`Delete ${entry.title}`} className="rounded-lg px-2 py-1 text-sm text-red-600 hover:bg-red-50">
            ✕
          </button>
        </div>
      </div>

      {entry.summary && (
        <div className="mt-2">
          {/* whitespace-pre-line keeps the line breaks you typed */}
          <p className={`whitespace-pre-line wrap-break-word text-sm text-slate-600 ${isLong && !expanded ? 'line-clamp-3' : ''}`}>{entry.summary}</p>
          {isLong && (
            <button onClick={() => setExpanded(!expanded)} className="mt-1 text-xs font-medium text-indigo-600 hover:underline">
              {expanded ? 'Show less' : 'Show more'}
            </button>
          )}
        </div>
      )}

      {(entry.source_url || entry.topic_name || entry.tags.length > 0) && (
        <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs">
          {entry.source_url && (
            <a href={entry.source_url} target="_blank" rel="noopener noreferrer" className="rounded-full bg-slate-100 px-2.5 py-0.5 text-slate-600 hover:bg-slate-200">
              🔗 {displayHost(entry.source_url)} ↗
            </a>
          )}
          {entry.topic_name && (
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-slate-600">
              📚 {entry.topic_name}
              {entry.subject_name && <span className="text-slate-400"> · {entry.subject_name}</span>}
            </span>
          )}
          {entry.tags.map((tag) => (
            <button key={tag} onClick={() => onTagClick(tag)} className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-indigo-700 hover:bg-indigo-100">
              #{tag}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
