import api from './client'

// One small function per backend endpoint. Each returns just the data.
const get = (url) => api.get(url).then((r) => r.data)
const post = (url, body) => api.post(url, body).then((r) => r.data)
const patch = (url, body) => api.patch(url, body).then((r) => r.data)
const del = (url) => api.delete(url).then(() => null)

export const syllabusApi = {
  // Exams
  listExams: () => get('/api/exams'),
  createExam: (data) => post('/api/exams', data), // { name, exam_date? }
  updateExam: (id, data) => patch(`/api/exams/${id}`, data),
  deleteExam: (id) => del(`/api/exams/${id}`),

  // Copy an exam with its subjects and topics (progress is not copied). name is optional.
  duplicateExam: (id, name) => post(`/api/exams/${id}/duplicate`, name ? { name } : {}),
  // The exam's subjects and topics as text ("# Subject" lines + one topic per line).
  outline: (id) => get(`/api/exams/${id}/outline`),
  // Library exams (update #22): what changed in the official syllabus since you added it,
  // and apply the picked changes: { add: [{subject, topic}], rename: [{subject, old}], remove: [{subject, topic}] }.
  // Sending nothing just dismisses the notice.
  libraryUpdate: (id) => get(`/api/exams/${id}/library-update`),
  applyLibraryUpdate: (id, picks) => post(`/api/exams/${id}/library-update`, picks),
  // Add subjects/topics from text. preview = true only counts, changes nothing.
  importText: (id, text, preview = false) => post(`/api/exams/${id}/import`, { text, preview }),

  // Subjects (they live inside an exam)
  listAllSubjects: () => get('/api/subjects'), // every subject, with its exam name (for dropdowns)
  listSubjects: (examId) => get(`/api/exams/${examId}/subjects`),
  createSubject: (examId, name) => post(`/api/exams/${examId}/subjects`, { name }),
  updateSubject: (id, name) => patch(`/api/subjects/${id}`, { name }),
  deleteSubject: (id) => del(`/api/subjects/${id}`),
  // Save a new order: ids = every subject of the exam, in the new order.
  reorderSubjects: (examId, ids) => post(`/api/exams/${examId}/subjects/reorder`, { ids }),
  reorderTopics: (subjectId, ids) => post(`/api/subjects/${subjectId}/topics/reorder`, { ids }),

  // Topics (they live inside a subject)
  listTopics: (subjectId) => get(`/api/subjects/${subjectId}/topics`),
  createTopic: (subjectId, name) => post(`/api/subjects/${subjectId}/topics`, { name }),
  updateTopic: (id, data) => patch(`/api/topics/${id}`, data), // { name? , status? }
  deleteTopic: (id) => del(`/api/topics/${id}`),
}
