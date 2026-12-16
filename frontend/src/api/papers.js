import api from './client'

// Past papers of YOUR exams (update #24).
export const papersApi = {
  // Your exams as cards for the Mock Tests page: { exams: [{ exam_id, name, exam_date, paper_count, tests,
  // last_score_percent, last_test_date }], other_tests }
  mockExams: () => api.get('/api/mock-tests/exams').then((r) => r.data),
  // One exam's official papers, newest first. Each has attempts, latest (your last score) and pyq_count.
  // { exam_id, exam_name, catalog_id, conducting_body, official_url, papers: [...] }
  forExam: (examId) => api.get(`/api/exams/${examId}/papers`).then((r) => r.data),
}
