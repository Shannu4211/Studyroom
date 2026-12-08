import { formatDay } from '../utils/dates'
import { formatMarks, formatPercent } from '../utils/mockTests'

// One mock test in the list. Props: test, onEdit(), onDelete()
export default function MockTestCard({ test, onEdit, onDelete }) {
  const scoreColor = test.score_percent >= 60 ? 'text-emerald-700' : test.score_percent >= 40 ? 'text-amber-700' : 'text-rose-700'
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <div className="flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <h3 className="wrap-break-word font-medium">{test.name}</h3>
          <p className="text-xs text-slate-500">
            {formatDay(test.date)}
            {test.exam_name && ` · ${test.exam_name}`}
            {test.time_taken_min && ` · ${test.time_taken_min} min`}
          </p>
        </div>
        <div className="shrink-0 text-right">
          <p className={`text-lg font-semibold ${scoreColor}`}>
            {formatMarks(test.scored_marks)}/{formatMarks(test.total_marks)}
          </p>
          <p className="text-xs text-slate-500">{formatPercent(test.score_percent)}</p>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap gap-1.5 text-xs">
        <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-indigo-700">Accuracy {formatPercent(test.accuracy_percent)}</span>
        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-slate-600">
          ✓ {test.correct} · ✗ {test.wrong}
          {test.unattempted !== null ? ` · ${test.unattempted} left` : ` · ${test.attempted} attempted`}
        </span>
        {test.weak_subjects.map((s) => (
          <span key={s.id} className="rounded-full bg-rose-50 px-2.5 py-0.5 text-rose-700">
            Weak: {s.name}
          </span>
        ))}
      </div>

      {test.sections.length > 0 && (
        <ul className="mt-3 space-y-1.5">
          {test.sections.map((s, i) => (
            <li key={i} className="text-xs">
              <div className="flex justify-between gap-2">
                <span className="truncate text-slate-600">{s.subject_name ?? s.name}</span>
                <span className="shrink-0 text-slate-500">
                  {formatMarks(s.scored_marks)}/{formatMarks(s.total_marks)} · {formatPercent(s.score_percent)}
                </span>
              </div>
              <div className="mt-0.5 h-1.5 overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
                <div className={`h-full rounded-full ${s.score_percent >= 60 ? 'bg-emerald-500' : s.score_percent >= 40 ? 'bg-amber-400' : 'bg-rose-400'}`} style={{ width: `${Math.max(0, Math.min(100, s.score_percent))}%` }} />
              </div>
            </li>
          ))}
        </ul>
      )}

      {test.notes && <p className="mt-2 whitespace-pre-line wrap-break-word text-sm text-slate-600">{test.notes}</p>}

      <div className="mt-3 flex justify-end gap-1">
        <button onClick={onEdit} className="rounded-lg px-2 py-1 text-sm text-slate-500 hover:bg-slate-100">
          Edit
        </button>
        <button onClick={onDelete} className="rounded-lg px-2 py-1 text-sm text-red-600 hover:bg-red-50">
          Delete
        </button>
      </div>
    </div>
  )
}
