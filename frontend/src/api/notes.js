import api from './client'

// Same limit as the server (backend/app/schemas/notes.py).
export const MAX_NOTE_CHARS = 50000

// Drop empty filters so we don't send "?q=&tag=" to the server.
const clean = (params) => Object.fromEntries(Object.entries(params).filter(([, v]) => v !== '' && v != null))

export const notesApi = {
  // params: { q, tag, subject_id, topic_id, pinned, skip, limit } -> { items, total }
  list: (params = {}) => api.get('/api/notes', { params: clean(params) }).then((r) => r.data),
  get: (id) => api.get(`/api/notes/${id}`).then((r) => r.data),
  create: (data) => api.post('/api/notes', data).then((r) => r.data),
  // Send only the fields that changed (autosave does this).
  update: (id, data) => api.patch(`/api/notes/${id}`, data).then((r) => r.data),
  remove: (id) => api.delete(`/api/notes/${id}`).then(() => null),
}
