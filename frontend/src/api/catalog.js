import api from './client'

// Exam library: ready-made syllabi of popular central government exams.
export const catalogApi = {
  // Every library exam (without the full syllabus). `added_exam_id` = your exam made from it, if any.
  list: () => api.get('/api/catalog/exams').then((r) => r.data),
  // One library exam with its pattern (stages, papers) and full syllabus.
  get: (id) => api.get(`/api/catalog/exams/${id}`).then((r) => r.data),
  // Copy it into your exams. data = { name?, exam_date? }. Returns your new exam.
  add: (id, data) => api.post(`/api/catalog/exams/${id}/add`, data).then((r) => r.data),
  // Save a recommended book to your Resources. The server stores each book only once per user,
  // so saving again is harmless. Returns { resource_id, created }.
  saveBook: (id, title, subjectId = null) =>
    api.post(`/api/catalog/exams/${id}/books/save`, { title, subject_id: subjectId }).then((r) => r.data),
}
