import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { groupByYear, paperPreset } from '../utils/pastPapers'

const SHOW_YEARS = 2 // the older years open with "Show all"

// Official past question papers of one library exam (update #19), grouped by year.
// "Open paper" opens the official PDF; "Log my score" opens Mock Tests with the form filled in.
// Props:
//   examName - the library exam's short name, e.g. "UPSC CSE"
//   papers   - [{ year, title, url, total_marks, total_questions, ... }], newest first
//   myExamId - your exam made from this library exam (so the score is linked to it), or null
export default function PastPapers({ examName, papers, myExamId }) {
  const navigate = useNavigate()
  const [showAll, setShowAll] = useState(false)
  if (!papers?.length) return null
  const years = groupByYear(papers)
  const shown = showAll ? years : years.slice(0, SHOW_YEARS)

  function logScore(paper) {
    // Router "state" carries the data to the Mock Tests page without putting it in the URL.
    navigate('/mock-tests', { state: { preset: paperPreset(examName, paper, myExamId) } })
  }

  return (
    <section>
      <h2 className="mt-8 text-lg font-semibold">📄 Past question papers</h2>
      <p className="mt-1 text-sm text-slate-500">
        Official copies from the exam body. Solve one with a timer, then log your score to track it with your mock tests.
      </p>
      <div className="mt-3 space-y-3">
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
                  </span>
                  <a href={p.url} target="_blank" rel="noreferrer" className="rounded-lg px-2 py-1 text-xs text-indigo-600 ring-1 ring-indigo-200 hover:bg-indigo-50">
                    Open paper ↗
                  </a>
                  <button onClick={() => logScore(p)} className="rounded-lg bg-indigo-600 px-2 py-1 text-xs font-medium text-white hover:bg-indigo-700">
                    ✍ Log my score
                  </button>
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
    </section>
  )
}
