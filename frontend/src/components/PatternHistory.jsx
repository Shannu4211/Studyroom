import { useState } from 'react'

const SHOW_FIRST = 4 // the rest open with "Show all"

// "How the exam changed": a timeline of pattern changes, newest first (update #19).
// Props: changes = [{ year, title, details, source_url }] from the exam library, already newest first.
export default function PatternHistory({ changes }) {
  const [showAll, setShowAll] = useState(false)
  if (!changes?.length) return null
  const shown = showAll ? changes : changes.slice(0, SHOW_FIRST)

  return (
    <section>
      <h2 className="mt-8 text-lg font-semibold">📅 How the pattern changed</h2>
      <p className="mt-1 text-sm text-slate-500">Changes from the official notices, newest first. Old papers may follow an older pattern.</p>
      {/* A simple timeline: a line on the left with a dot for each change */}
      <ol className="mt-3 space-y-4 border-l-2 border-slate-200 pl-5">
        {shown.map((c, i) => (
          <li key={`${c.year}-${c.title}`} className="relative">
            <span className="absolute top-1.5 -left-[27px] h-3 w-3 rounded-full border-2 border-white bg-indigo-500" aria-hidden="true" />
            <p className="text-sm font-medium text-slate-800">
              <span className="mr-2 text-indigo-600">{c.year}</span>
              {c.title}
              {i === 0 && <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-normal text-amber-800">⚠ Latest change</span>}
            </p>
            <p className="mt-0.5 text-sm text-slate-600">{c.details}</p>
            {c.source_url && (
              <a href={c.source_url} target="_blank" rel="noreferrer" className="mt-0.5 inline-block text-xs text-indigo-600 hover:underline">
                Official notice ↗
              </a>
            )}
          </li>
        ))}
      </ol>
      {changes.length > SHOW_FIRST && (
        <button onClick={() => setShowAll(!showAll)} className="mt-3 text-sm text-indigo-600 hover:underline">
          {showAll ? 'Show fewer' : `Show all ${changes.length} changes`}
        </button>
      )}
    </section>
  )
}
