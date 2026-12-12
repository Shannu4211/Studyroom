import { MISSING_TEXT, READINESS_PARTS, readinessLevel } from '../utils/readiness'

// Readiness score (update #21). Two small components:
//   <ReadinessBadge readiness={r} />      "Ready 62 · Getting there" (for lists)
//   <ReadinessBreakdown readiness={r} />  the score with each part (for the exam page)
// `readiness` = { score, syllabus, revision, mocks, mock_tests, missing } from the API, or null.

export function ReadinessBadge({ readiness }) {
  const level = readinessLevel(readiness?.score)
  if (!level) return null
  return (
    <span title="Readiness score: syllabus, revisions and mock tests" className={`rounded-full px-2 py-0.5 text-xs font-medium ${level.style}`}>
      Ready {readiness.score} · {level.label}
    </span>
  )
}

export function ReadinessBreakdown({ readiness }) {
  const level = readinessLevel(readiness?.score)
  if (!level) return null
  return (
    <div className="mt-4 rounded-xl border border-slate-200 p-4">
      <div className="flex flex-wrap items-baseline gap-2">
        <span className="text-sm text-slate-500">Readiness</span>
        <span className="text-2xl font-semibold">{readiness.score}</span>
        <span className="text-sm text-slate-400">/ 100</span>
        <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${level.style}`}>{level.label}</span>
      </div>
      <ul className="mt-3 space-y-2">
        {READINESS_PARTS.map((part) => {
          const value = readiness[part.key]
          return (
            <li key={part.key} title={part.hint}>
              <div className="flex justify-between gap-2 text-sm">
                <span>
                  {part.label} <span className="text-xs text-slate-400">({part.weight}%)</span>
                </span>
                <span className="shrink-0 text-slate-600">
                  {value === null ? '—' : `${value}%`}
                  {part.key === 'mocks' && readiness.mock_tests > 0 && (
                    <span className="text-xs text-slate-400"> · {readiness.mock_tests} {readiness.mock_tests === 1 ? 'test' : 'tests'}</span>
                  )}
                </span>
              </div>
              {value === null ? (
                <p className="text-xs text-slate-400">{MISSING_TEXT[part.key]} (left out of the score for now)</p>
              ) : (
                <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
                  <div className="h-full rounded-full bg-indigo-500" style={{ width: `${value}%` }} />
                </div>
              )}
            </li>
          )
        })}
      </ul>
    </div>
  )
}
