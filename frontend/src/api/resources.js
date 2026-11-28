import api from './client'

// Drop empty filters so we don't send "?q=&type=" to the server.
const clean = (params) => Object.fromEntries(Object.entries(params).filter(([, v]) => v !== '' && v != null))

export const resourcesApi = {
  // params: { q, type, tag, subject_id, topic_id, skip, limit } -> { items, total }
  list: (params = {}) => api.get('/api/resources', { params: clean(params) }).then((r) => r.data),
  // data: { title, url, type, note, subject_id, topic_id, tags }
  create: (data) => api.post('/api/resources', data).then((r) => r.data),
  update: (id, data) => api.patch(`/api/resources/${id}`, data).then((r) => r.data),
  remove: (id) => api.delete(`/api/resources/${id}`).then(() => null),
}
