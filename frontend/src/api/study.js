import api from './client'

export const sessionsApi = {
  // data: { minutes, started_at, ended_at, date, topic_id? }. Sending the same session twice is safe.
  create: (data) => api.post('/api/sessions', data).then((r) => r.data),
  // Newest first. Returns { items, total }.
  list: (skip = 0, limit = 20) => api.get('/api/sessions', { params: { skip, limit } }).then((r) => r.data),
  remove: (id) => api.delete(`/api/sessions/${id}`).then(() => null),
}

export const statsApi = {
  // today: "YYYY-MM-DD" in the user's time zone. range (for the per-subject totals): 'week' | '30d' | 'all'
  get: (today, range = 'week') => api.get('/api/stats', { params: { today, range } }).then((r) => r.data),
}
