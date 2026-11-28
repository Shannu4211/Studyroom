import api from './client'

const examParam = (examId) => (examId ? { exam_id: examId } : {})

export const mockTestsApi = {
  // Newest first. Returns { items, total }.
  list: (examId = '', skip = 0, limit = 20) =>
    api.get('/api/mock-tests', { params: { ...examParam(examId), skip, limit } }).then((r) => r.data),
  // { count, average_score_percent, best, latest, average_accuracy_percent, trend, weak_subjects }
  summary: (examId = '') => api.get('/api/mock-tests/summary', { params: examParam(examId) }).then((r) => r.data),
  create: (data) => api.post('/api/mock-tests', data).then((r) => r.data),
  update: (id, data) => api.patch(`/api/mock-tests/${id}`, data).then((r) => r.data),
  remove: (id) => api.delete(`/api/mock-tests/${id}`).then(() => null),
}
