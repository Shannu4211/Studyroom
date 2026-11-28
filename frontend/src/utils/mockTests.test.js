// Run with:  npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { accuracyPercent, formatMarks, formatPercent, numbersProblem, scorePercent } from './mockTests.js'

test('score percent matches the server (1 decimal, negative allowed)', () => {
  assert.equal(scorePercent(110.6, 200), 55.3)
  assert.equal(scorePercent(120, 200), 60)
  assert.equal(scorePercent(-6.6, 200), -3.3)
  assert.equal(scorePercent(10, 0), null)
  assert.equal(scorePercent('', 200), 0) // an empty box counts as 0
  assert.equal(scorePercent('abc', 200), null)
})

test('accuracy percent, with no divide-by-zero', () => {
  assert.equal(accuracyPercent(60, 80), 75)
  assert.equal(accuracyPercent(2, 3), 66.7)
  assert.equal(accuracyPercent(0, 0), null)
})

test('formatting', () => {
  assert.equal(formatPercent(55.3), '55.3%')
  assert.equal(formatPercent(null), '–')
  assert.equal(formatMarks(120), '120')
  assert.equal(formatMarks(110.6), '110.6')
  assert.equal(formatMarks(1 / 3), '0.33')
})

test('the form warns about numbers that do not fit together', () => {
  const ok = { total_marks: 200, scored_marks: 110, total_questions: 100, attempted: 80, correct: 60, wrong: 20 }
  assert.equal(numbersProblem(ok), '')
  assert.equal(numbersProblem({ ...ok, total_questions: null }), '')
  assert.match(numbersProblem({ ...ok, total_marks: 0 }), /more than 0/)
  assert.match(numbersProblem({ ...ok, scored_marks: 201 }), /more than total/)
  assert.match(numbersProblem({ ...ok, scored_marks: -201 }), /below minus/)
  assert.match(numbersProblem({ ...ok, correct: 70 }), /Correct \+ wrong/)
  assert.match(numbersProblem({ ...ok, attempted: 101, total_questions: 100 }), /number of questions/)
})
