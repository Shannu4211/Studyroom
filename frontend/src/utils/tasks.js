const PRIORITY_RANK = { high: 0, medium: 1, low: 2 }

// Used for the priority dropdowns and badges.
export const PRIORITIES = [
  { value: 'high', label: 'High', style: 'bg-red-50 text-red-700' },
  { value: 'medium', label: 'Medium', style: 'bg-amber-50 text-amber-700' },
  { value: 'low', label: 'Low', style: 'bg-slate-100 text-slate-600' },
]

// Same order the server uses: by day, unfinished first, high priority first, oldest first.
// We sort again here after local changes, so the list stays in order without reloading.
export function sortTasks(tasks) {
  return [...tasks].sort(
    (a, b) =>
      a.date.localeCompare(b.date) ||
      Number(a.done) - Number(b.done) ||
      (PRIORITY_RANK[a.priority] ?? 1) - (PRIORITY_RANK[b.priority] ?? 1) ||
      a.created_at.localeCompare(b.created_at),
  )
}

// Same shape as the syllabus progress from the API: { total, done, percent }
export function taskProgress(tasks) {
  const total = tasks.length
  const done = tasks.filter((t) => t.done).length
  return { total, done, percent: total ? Math.round((done * 100) / total) : 0 }
}
