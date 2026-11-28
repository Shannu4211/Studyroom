// [{ exam_name, ...subject }] -> [[examName, [subjects...]], ...] (keeps the order).
// Used to build <optgroup> dropdowns: one group per exam.
export function groupByExam(subjects) {
  const groups = new Map()
  for (const s of subjects) {
    if (!groups.has(s.exam_name)) groups.set(s.exam_name, [])
    groups.get(s.exam_name).push(s)
  }
  return [...groups.entries()]
}
