import api from './client'

const clean = (params) => Object.fromEntries(Object.entries(params).filter(([, v]) => v !== '' && v != null))

// Same limit as the server (backend/app/schemas/current_affairs.py).
export const MAX_SUMMARY_CHARS = 2000

export const currentAffairsApi = {
  // params: { q, category, tag, topic_id, from, to, skip, limit } -> { items, total }
  list: (params = {}) => api.get('/api/current-affairs', { params: clean(params) }).then((r) => r.data),
  // data: { date, title, summary, category, tags, source_url, linked_topic_id }
  create: (data) => api.post('/api/current-affairs', data).then((r) => r.data),
  update: (id, data) => api.patch(`/api/current-affairs/${id}`, data).then((r) => r.data),
  remove: (id) => api.delete(`/api/current-affairs/${id}`).then(() => null),
}
