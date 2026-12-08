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

// Move the item at `index` one place up (-1) or down (+1). Returns a NEW list (the old one is unchanged).
export function moveItem(list, index, direction) {
  const target = index + direction
  if (target < 0 || target >= list.length) return list
  const copy = [...list]
  ;[copy[index], copy[target]] = [copy[target], copy[index]]
  return copy
}
