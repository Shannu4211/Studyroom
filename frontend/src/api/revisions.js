import api from './client'

// `today` is always "YYYY-MM-DD" in the user's own time zone (the server runs on UTC).
export const revisionsApi = {
  // { overdue, due_today, upcoming, later_count, fully_revised, unscheduled, truncated, ... }
  list: (today, days = 14, examId = '') =>
    api.get('/api/revisions', { params: { today, days, ...(examId ? { exam_id: examId } : {}) } }).then((r) => r.data),
  // One revision finished today. Returns { revision_stage, next_revision_at, fully_revised }.
  done: (topicId, today) => api.post(`/api/revisions/${topicId}/done`, { today }).then((r) => r.data),
  // Not today: move the revision to today + days (1 to 30). The stage stays the same.
  postpone: (topicId, today, days) => api.post(`/api/revisions/${topicId}/postpone`, { today, days }).then((r) => r.data),
  // Schedule finished topics that have no revision date yet. Returns { scheduled }.
  scheduleExisting: (today, examId = '') =>
    api.post('/api/revisions/schedule-existing', { today, ...(examId ? { exam_id: examId } : {}) }).then((r) => r.data),
}
