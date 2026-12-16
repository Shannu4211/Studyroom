// Past papers (update #19): helpers shared by the library page and your own exam's page.

// What "Log my score" fills in on the Mock Tests form for one past paper.
// examName = the library exam's short name (e.g. "UPSC CSE"); myExamId = your exam made from it, or null.
// paper_url is kept on the test, so the paper shows a "✓ your score" mark afterwards.
export function paperPreset(examName, paper, myExamId) {
  return {
    name: `${examName} ${paper.title}`.slice(0, 200), // the form allows 200 characters
    exam_id: myExamId ?? '',
    total_marks: paper.total_marks ?? null,
    total_questions: paper.total_questions ?? null,
    paper_url: paper.url,
    paper_title: paper.title,
  }
}

// What "Note a question" fills in on the PYQ form for one past paper.
export function pyqPreset(paper) {
  return {
    year: paper.year,
    paper: paper.title.slice(0, 50), // the PYQ "paper" box allows 50 characters
    paper_url: paper.url,
    paper_title: paper.title,
  }
}

// "✓ 112/200 · 56%" for the paper's latest attempt, plus how many times: "· 3 attempts". null = not attempted.
export function attemptLabel(paper) {
  const last = paper.latest
  if (!last) return null
  const marks = (n) => (Number.isInteger(n) ? String(n) : String(Math.round(n * 100) / 100))
  const times = paper.attempts > 1 ? ` · ${paper.attempts} attempts` : ''
  return `✓ ${marks(last.scored_marks)}/${marks(last.total_marks)} · ${last.score_percent}%${times}`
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
