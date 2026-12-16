import { useState } from 'react'
import { attemptLabel, groupByYear } from '../utils/pastPapers'

const SHOW_YEARS = 2 // the older years open with "Show all"

// Official past question papers of one exam (updates #19 and #24), grouped by year.
// "Open paper" opens the official PDF. The other buttons only show when the page gives a function:
//   onLogScore(paper)  "✍ Log my score": the Mock Tests form, already filled in
//   onNote(paper)      "📝 Note a question": the PYQ form, with the paper already chosen
// Papers can carry your own data (from your exam's page): `latest` (your last score), `attempts`, `pyq_count`.
// Props: papers (newest first), onLogScore?, onNote?
export default function PastPapers({ papers, onLogScore, onNote }) {
  const [showAll, setShowAll] = useState(false)
  if (!papers?.length) return null
  const years = groupByYear(papers)
  const shown = showAll ? years : years.slice(0, SHOW_YEARS)

  return (
    <div>
      <div className="space-y-3">
        {shown.map((group) => (
          <div key={group.year} className="rounded-xl border border-slate-200 bg-white">
            <p className="border-b border-slate-100 px-4 py-2 text-sm font-semibold text-slate-700">{group.year}</p>
            <ul className="divide-y divide-slate-100">
              {group.papers.map((p) => (
                <li key={p.url} className="flex flex-wrap items-center gap-2 px-4 py-2 text-sm">
                  <span className="min-w-0 flex-1">
                    {p.title}
                    {p.total_questions && (
                      <span className="ml-2 text-xs text-slate-400">
                        {p.total_questions} Q · {p.total_marks} marks{p.duration_min ? ` · ${p.duration_min} min` : ''}
                      </span>
                    )}
                    {/* Your own data for this paper */}
                    {(p.latest || p.pyq_count > 0) && (
                      <span className="mt-0.5 flex flex-wrap gap-2 text-xs">
                        {p.latest && (
                          <span title="Your latest score on this paper" className="rounded-full bg-emerald-50 px-2 py-0.5 text-emerald-700">
                            {attemptLabel(p)}
                          </span>
                        )}
                        {p.pyq_count > 0 && (
                          <span title="Questions you noted from this paper" className="rounded-full bg-violet-50 px-2 py-0.5 text-violet-700">
                            📝 {p.pyq_count} noted
                          </span>
                        )}
                      </span>
                    )}
                  </span>
                  <a href={p.url} target="_blank" rel="noreferrer" className="rounded-lg px-2 py-1 text-xs text-indigo-600 ring-1 ring-indigo-200 hover:bg-indigo-50">
                    Open paper ↗
                  </a>
                  {onNote && (
                    <button onClick={() => onNote(p)} className="rounded-lg px-2 py-1 text-xs text-violet-700 ring-1 ring-violet-200 hover:bg-violet-50">
                      📝 Note a question
                    </button>
                  )}
                  {onLogScore && (
                    <button onClick={() => onLogScore(p)} className="rounded-lg bg-indigo-600 px-2 py-1 text-xs font-medium text-white hover:bg-indigo-700">
                      {p.latest ? '✍ Log again' : '✍ Log my score'}
                    </button>
                  )}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      {years.length > SHOW_YEARS && (
        <button onClick={() => setShowAll(!showAll)} className="mt-3 text-sm text-indigo-600 hover:underline">
          {showAll ? 'Show fewer years' : `Show all ${years.length} years`}
        </button>
      )}
    </div>
  )
}
