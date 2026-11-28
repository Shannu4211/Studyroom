// Small helpers for the revision planner (spaced repetition).
// The schedule itself is worked out on the server; these only turn it into friendly text.
import { daysBetween, formatShort } from './dates.js'

export const TOTAL_REVISIONS = 4 // revisions after 1, 7, 30 and 90 days

// `days` = days from today until the due date (negative = overdue), as sent by the API.
export function dueLabel(days) {
  if (days < -1) return `${-days} days overdue`
  if (days === -1) return '1 day overdue'
  if (days === 0) return 'Due today'
  if (days === 1) return 'Tomorrow'
  return `In ${days} days`
}

// "Revision 2 of 4"
export function stageLabel(revisionNumber, total = TOTAL_REVISIONS) {
  return `Revision ${revisionNumber} of ${total}`
}

// The small chip shown on a topic in the Syllabus list, or null for no chip.
// Returns { text, tone } where tone is 'due' (today or late), 'later' or 'done'.
export function topicRevisionChip(topic, today) {
  if (topic.status !== 'done') return null
  if ((topic.revision_stage ?? 0) >= TOTAL_REVISIONS) return { text: '✓ Fully revised', tone: 'done' }
  if (!topic.next_revision_at) return null // finished before the planner existed: not scheduled yet
  const days = daysBetween(today, topic.next_revision_at)
  if (days < 0) return { text: '🔁 Revision overdue', tone: 'due' }
  if (days === 0) return { text: '🔁 Revise today', tone: 'due' }
  return { text: `🔁 Revise ${formatShort(topic.next_revision_at)}`, tone: 'later' }
}
