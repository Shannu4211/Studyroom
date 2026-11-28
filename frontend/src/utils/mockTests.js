// Small helpers for the mock test page. The server sends the same numbers;
// these are used to show them LIVE while you type in the form.

// Score % = scored / total, 1 decimal. null if it can't be worked out yet.
export function scorePercent(scored, total) {
  const s = Number(scored)
  const t = Number(total)
  if (!Number.isFinite(s) || !Number.isFinite(t) || t <= 0) return null
  return Math.round((s * 1000) / t) / 10
}

// Accuracy % = correct / attempted, 1 decimal. null when nothing was attempted.
export function accuracyPercent(correct, attempted) {
  const c = Number(correct)
  const a = Number(attempted)
  if (!Number.isFinite(c) || !Number.isFinite(a) || a <= 0) return null
  return Math.round((c * 1000) / a) / 10
}

// 55.3 -> "55.3%", null -> "–"
export function formatPercent(value) {
  return value === null || value === undefined ? '–' : `${value}%`
}

// 110.6 -> "110.6", 120 -> "120"
export function formatMarks(value) {
  return Number.isInteger(value) ? String(value) : String(Math.round(value * 100) / 100)
}

// The same rules the server checks, so the form can warn before saving. Returns a message or ''.
export function numbersProblem({ total_marks, scored_marks, total_questions, attempted, correct, wrong }) {
  if (!(total_marks > 0)) return 'Total marks must be more than 0.'
  if (scored_marks > total_marks) return "Scored marks can't be more than total marks."
  if (scored_marks < -total_marks) return "Scored marks can't be below minus the total marks."
  if (correct + wrong > attempted) return "Correct + wrong can't be more than attempted."
  if (total_questions !== null && attempted > total_questions) return "Attempted can't be more than the number of questions."
  return ''
}
