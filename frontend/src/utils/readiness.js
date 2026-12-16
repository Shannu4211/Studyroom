// Readiness score (update #21): helpers for showing it. The server works the numbers out
// (backend/app/core/readiness.py); here we only choose words and colours.

// The parts, in the order they're shown, with the same weights as the server.
export const READINESS_PARTS = [
  { key: 'syllabus', label: 'Syllabus done', weight: 50, hint: 'High-priority topics count most' },
  { key: 'revision', label: 'Revisions on time', weight: 20, hint: 'Done topics whose revision isn’t overdue' },
  { key: 'mocks', label: 'Mock test average', weight: 30, hint: 'Your latest 5 mock tests for this exam' },
]

// Why a part has no number yet.
export const MISSING_TEXT = {
  revision: 'Mark topics as done to start this',
  mocks: 'Log a mock test for this exam to add this',
}

// Words and colour for a score (null = nothing to measure yet).
export function readinessLevel(score) {
  if (score === null || score === undefined) return null
  if (score >= 70) return { label: 'On track', style: 'bg-emerald-100 text-emerald-800' }
  if (score >= 40) return { label: 'Getting there', style: 'bg-amber-100 text-amber-800' }
  return { label: 'Early days', style: 'bg-rose-100 text-rose-800' }
}
