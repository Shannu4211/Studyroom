// Run with:  npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { attemptLabel, groupByYear, paperPreset, pyqPreset } from './pastPapers.js'

test('"Log my score" fills in the name, exam and marks', () => {
  const paper = { title: 'Prelims 2024: GS I', total_marks: 200, total_questions: 100, url: 'https://upsc.gov.in/a.pdf' }
  assert.deepEqual(paperPreset('UPSC CSE', paper, 'e1'), {
    name: 'UPSC CSE Prelims 2024: GS I',
    exam_id: 'e1',
    total_marks: 200,
    total_questions: 100,
    paper_url: 'https://upsc.gov.in/a.pdf',
    paper_title: 'Prelims 2024: GS I',
  })
  // Not added to your exams yet, and a paper with no marks in the pattern
  assert.deepEqual(paperPreset('X', { title: 'T', url: 'https://u/x.pdf' }, null), {
    name: 'X T',
    exam_id: '',
    total_marks: null,
    total_questions: null,
    paper_url: 'https://u/x.pdf',
    paper_title: 'T',
  })
  assert.equal(paperPreset('X', { title: 'a'.repeat(300) }, null).name.length, 200)
})

test('papers are grouped by year, keeping their order', () => {
  const papers = [
    { year: 2024, title: 'A' },
    { year: 2024, title: 'B' },
    { year: 2023, title: 'C' },
  ]
  assert.deepEqual(groupByYear(papers), [
    { year: 2024, papers: [papers[0], papers[1]] },
    { year: 2023, papers: [papers[2]] },
  ])
  assert.deepEqual(groupByYear([]), [])
})

test('"Note a question" fills in the year, paper and link (the paper box holds 50 characters)', () => {
  const paper = { year: 2023, title: 'Prelims 2023: General Studies Paper I', url: 'https://upsc.gov.in/b.pdf' }
  assert.deepEqual(pyqPreset(paper), {
    year: 2023,
    paper: 'Prelims 2023: General Studies Paper I',
    paper_url: 'https://upsc.gov.in/b.pdf',
    paper_title: 'Prelims 2023: General Studies Paper I',
  })
  assert.equal(pyqPreset({ ...paper, title: 'x'.repeat(80) }).paper.length, 50)
})

test('the attempt label shows your latest score and how many attempts', () => {
  assert.equal(attemptLabel({ latest: null, attempts: 0 }), null)
  const latest = { scored_marks: 112, total_marks: 200, score_percent: 56 }
  assert.equal(attemptLabel({ latest, attempts: 1 }), '✓ 112/200 · 56%')
  assert.equal(attemptLabel({ latest: { ...latest, scored_marks: 110.6, score_percent: 55.3 }, attempts: 3 }), '✓ 110.6/200 · 55.3% · 3 attempts')
})
