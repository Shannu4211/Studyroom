import { typeInfo } from '../utils/categories'
import { displayHost } from '../utils/links'

// One resource in the list.
// Props: resource, onEdit(), onDelete(), onTagClick(tag)
export default function ResourceCard({ resource, onEdit, onDelete, onTagClick }) {
  const type = typeInfo(resource.type)
  const where = resource.topic_name
    ? `${resource.topic_name}${resource.subject_name ? ` · ${resource.subject_name}` : ''}`
    : resource.subject_name

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <div className="flex items-start gap-3">
        <span className="mt-0.5 text-xl" title={type.label} aria-label={type.label}>
          {type.icon}
        </span>
        <div className="min-w-0 flex-1">
          {resource.url ? (
            // rel="noopener noreferrer": the opened site can't control this tab or see where you came from
            <a href={resource.url} target="_blank" rel="noopener noreferrer" className="wrap-break-word font-medium text-slate-800 hover:text-indigo-700 hover:underline">
              {resource.title} <span aria-hidden="true" className="text-slate-400">↗</span>
            </a>
          ) : (
            <p className="wrap-break-word font-medium text-slate-800">{resource.title}</p>
          )}
          <p className="text-xs text-slate-500">{resource.url ? displayHost(resource.url) : 'No link'} · {type.label}</p>
          {resource.note && <p className="mt-1 wrap-break-word text-sm text-slate-600">{resource.note}</p>}
        </div>
        <div className="flex shrink-0 gap-1">
          <button onClick={onEdit} className="rounded-lg px-2 py-1 text-sm text-slate-500 hover:bg-slate-100">
            Edit
          </button>
          <button onClick={onDelete} aria-label={`Delete ${resource.title}`} className="rounded-lg px-2 py-1 text-sm text-red-600 hover:bg-red-50">
            ✕
          </button>
        </div>
      </div>

      {(where || resource.tags.length > 0) && (
        <div className="mt-3 flex flex-wrap items-center gap-1.5 pl-9 text-xs">
          {where && <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-slate-600">📚 {where}</span>}
          {resource.tags.map((tag) => (
            <button key={tag} onClick={() => onTagClick(tag)} className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-indigo-700 hover:bg-indigo-100">
              #{tag}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
