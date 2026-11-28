import api from './client'

export const dashboardApi = {
  // Everything the home page needs, in one request. `today` is "YYYY-MM-DD" in the user's time zone.
  get: (today) => api.get('/api/dashboard', { params: { today } }).then((r) => r.data),
}
