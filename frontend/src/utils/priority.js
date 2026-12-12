// Topic priorities (update #18): High / Medium / Low.
// The server sends each topic's `priority` (your own choice, or the exam library's suggestion)
// and `priority_suggested` (true = it's only a suggestion). These helpers are shared by the
// topic list (your exams) and the exam library page.

export const PRIORITIES = [
  { value: 'high', label: 'High', icon: '🔴', style: 'bg-rose-100 text-rose-800' },
  { value: 'medium', label: 'Medium', icon: '🟡', style: 'bg-orange-50 text-orange-700' },
  { value: 'low', label: 'Low', icon: '⚪', style: 'bg-slate-100 text-slate-500' },
]

export function priorityInfo(value) {
  return PRIORITIES.find((p) => p.value === value) ?? null
}

// From this many logged PYQs on one topic, we suggest making it High.
export const PYQ_HINT_MIN = 3

// Should the row show "5 PYQs · make High?" ? Only when you have logged many PYQs on a topic
// that isn't High yet.
export function wantsHighHint(topic) {
  return (topic.pyq_count ?? 0) >= PYQ_HINT_MIN && topic.priority !== 'high'
}

// The library's suggested priority of one topic, worked out exactly like the server does:
// listed in high_priority -> 'high', in low_priority -> 'low', otherwise 'medium';
// a subject with both lists empty has no suggestions (null).
export function suggestedPriority(subject, topicName) {
  const high = subject.high_priority ?? []
  const low = subject.low_priority ?? []
  if (high.length === 0 && low.length === 0) return null
  if (high.includes(topicName)) return 'high'
  if (low.includes(topicName)) return 'low'
  return 'medium'
}
