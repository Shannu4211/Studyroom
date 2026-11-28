// Run with:  npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { daysBetween } from './dates.js'
import { dueLabel, stageLabel, topicRevisionChip } from './revision.js'

const TODAY = '2027-03-10'

test('days between two dates, across months, years and leap days', () => {
  assert.equal(daysBetween(TODAY, '2027-03-13'), 3)
  assert.equal(daysBetween(TODAY, '2027-03-07'), -3)
  assert.equal(daysBetween(TODAY, TODAY), 0)
  assert.equal(daysBetween('2027-12-31', '2028-01-01'), 1)
  assert.equal(daysBetween('2028-02-28', '2028-03-01'), 2) // 2028 has 29 February
})

test('due labels', () => {
  assert.equal(dueLabel(-9), '9 days overdue')
  assert.equal(dueLabel(-1), '1 day overdue')
  assert.equal(dueLabel(0), 'Due today')
  assert.equal(dueLabel(1), 'Tomorrow')
  assert.equal(dueLabel(5), 'In 5 days')
})

test('stage label', () => {
  assert.equal(stageLabel(1), 'Revision 1 of 4')
  assert.equal(stageLabel(4), 'Revision 4 of 4')
})

test('syllabus chip: nothing for topics that are not done or not scheduled', () => {
  assert.equal(topicRevisionChip({ status: 'in_progress', next_revision_at: null, revision_stage: 0 }, TODAY), null)
  assert.equal(topicRevisionChip({ status: 'not_started' }, TODAY), null)
  assert.equal(topicRevisionChip({ status: 'done', next_revision_at: null, revision_stage: 0 }, TODAY), null)
})

test('syllabus chip: due, overdue, later and fully revised', () => {
  assert.deepEqual(topicRevisionChip({ status: 'done', next_revision_at: '2027-03-08', revision_stage: 1 }, TODAY), {
    text: '🔁 Revision overdue',
    tone: 'due',
  })
  assert.deepEqual(topicRevisionChip({ status: 'done', next_revision_at: TODAY, revision_stage: 0 }, TODAY), {
    text: '🔁 Revise today',
    tone: 'due',
  })
  const later = topicRevisionChip({ status: 'done', next_revision_at: '2027-03-17', revision_stage: 1 }, TODAY)
  assert.equal(later.tone, 'later')
  assert.ok(later.text.startsWith('🔁 Revise ') && later.text.includes('17'))
  assert.deepEqual(topicRevisionChip({ status: 'done', next_revision_at: null, revision_stage: 4 }, TODAY), {
    text: '✓ Fully revised',
    tone: 'done',
  })
})
