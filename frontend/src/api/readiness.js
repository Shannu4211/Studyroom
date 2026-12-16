import api from './client'

export const readinessApi = {
  // Readiness score of every exam (update #21). `today` = "YYYY-MM-DD" in the user's time zone.
  list: (today) => api.get('/api/readiness', { params: { today } }).then((r) => r.data),
}
