import api from './client'

// Dates are "YYYY-MM-DD" strings. The server never guesses "today": we send it.
export const tasksApi = {
  // Tasks from one day to another (both included, at most 31 days)
  list: (from, to) => api.get('/api/tasks', { params: { from, to } }).then((r) => r.data),
  // Unfinished tasks from before `today`
  overdue: (today) => api.get('/api/tasks/overdue', { params: { today } }).then((r) => r.data),
  create: (data) => api.post('/api/tasks', data).then((r) => r.data), // { title, date, priority?, topic_id? }
  // Send only the fields that changed. topic_id: null unlinks the topic.
  update: (id, data) => api.patch(`/api/tasks/${id}`, data).then((r) => r.data),
  remove: (id) => api.delete(`/api/tasks/${id}`).then(() => null),
  // Move every unfinished task dated on or before `upTo` to `to`. Returns { moved }.
  moveUnfinished: (upTo, to) =>
    api.post('/api/tasks/move-unfinished', { up_to_date: upTo, to_date: to }).then((r) => r.data),
}
