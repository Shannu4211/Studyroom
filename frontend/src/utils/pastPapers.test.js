// Run with:  npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { groupByYear, paperPreset } from './pastPapers.js'

test('"Log my score" fills in the name, exam and marks', () => {
  const paper = { title: 'Prelims 2024: GS I', total_marks: 200, total_questions: 100 }
  assert.deepEqual(paperPreset('UPSC CSE', paper, 'e1'), {
    name: 'UPSC CSE Prelims 2024: GS I',
    exam_id: 'e1',
    total_marks: 200,
    total_questions: 100,
  })
  // Not added to your exams yet, and a paper with no marks in the pattern
  assert.deepEqual(paperPreset('X', { title: 'T' }, null), { name: 'X T', exam_id: '', total_marks: null, total_questions: null })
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
