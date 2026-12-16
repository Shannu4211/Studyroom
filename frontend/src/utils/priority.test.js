// Run with:  npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { priorityInfo, suggestedPriority, wantsHighHint } from './priority.js'

test('priority info by value', () => {
  assert.equal(priorityInfo('high').label, 'High')
  assert.equal(priorityInfo(null), null)
  assert.equal(priorityInfo('urgent'), null)
})

test('suggested priority follows the library lists', () => {
  const subject = { high_priority: ['Algebra'], low_priority: ['Statistics'] }
  assert.equal(suggestedPriority(subject, 'Algebra'), 'high')
  assert.equal(suggestedPriority(subject, 'Statistics'), 'low')
  assert.equal(suggestedPriority(subject, 'Geometry'), 'medium')
  // No lists at all = no suggestions for that subject
  assert.equal(suggestedPriority({ high_priority: [], low_priority: [] }, 'Algebra'), null)
  assert.equal(suggestedPriority({}, 'Algebra'), null)
})

test('the "make High?" hint needs 3+ PYQs on a topic that is not High', () => {
  assert.equal(wantsHighHint({ pyq_count: 3, priority: 'medium' }), true)
  assert.equal(wantsHighHint({ pyq_count: 5, priority: null }), true)
  assert.equal(wantsHighHint({ pyq_count: 2, priority: 'low' }), false)
  assert.equal(wantsHighHint({ pyq_count: 9, priority: 'high' }), false)
  assert.equal(wantsHighHint({}), false)
})
