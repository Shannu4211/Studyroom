// `progress` is { total, done, percent } (from the API, or worked out from a task list).
// `noun` is the word shown in the label: "topics" for the syllabus, "tasks" for the planner.
export default function ProgressBar({ progress, noun = 'topics' }) {
  const { total, done, percent } = progress
  return (
    <div>
      <div
        className="h-2 overflow-hidden rounded-full bg-slate-100"
        role="progressbar"
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div className="h-full rounded-full bg-indigo-500 transition-all" style={{ width: `${percent}%` }} />
      </div>
      <p className="mt-1 text-xs text-slate-500">
        {total === 0 ? `No ${noun} yet` : `${done}/${total} ${noun} done · ${percent}%`}
      </p>
    </div>
  )
}
