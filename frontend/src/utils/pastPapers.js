// Past papers (update #19): helpers shared by the library page and your own exam's page.

// What "Log my score" fills in on the Mock Tests form for one past paper.
// examName = the library exam's short name (e.g. "UPSC CSE"); myExamId = your exam made from it, or null.
export function paperPreset(examName, paper, myExamId) {
  return {
    name: `${examName} ${paper.title}`.slice(0, 200), // the form allows 200 characters
    exam_id: myExamId ?? '',
    total_marks: paper.total_marks ?? null,
    total_questions: paper.total_questions ?? null,
  }
}

// Papers grouped by year, newest year first: [{ year, papers: [...] }].
// The server already sends them newest first, so the order inside a year is kept.
export function groupByYear(papers) {
  const groups = []
  for (const p of papers) {
    const last = groups[groups.length - 1]
    if (last && last.year === p.year) last.papers.push(p)
    else groups.push({ year: p.year, papers: [p] })
  }
  return groups
}
