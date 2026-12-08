// Run with:  npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { groupByExam, moveItem } from './subjects.js'

test('moving an item up or down', () => {
  const list = ['a', 'b', 'c']
  assert.deepEqual(moveItem(list, 1, -1), ['b', 'a', 'c'])
  assert.deepEqual(moveItem(list, 1, 1), ['a', 'c', 'b'])
  assert.equal(moveItem(list, 0, -1), list) // the first can't go up
  assert.equal(moveItem(list, 2, 1), list) // the last can't go down
  assert.deepEqual(list, ['a', 'b', 'c']) // the original list is never changed
})

test('subjects are grouped by exam, keeping their order', () => {
  const groups = groupByExam([
    { id: 1, exam_name: 'UPSC' },
    { id: 2, exam_name: 'SSC' },
    { id: 3, exam_name: 'UPSC' },
  ])
  assert.deepEqual(groups.map(([name, list]) => [name, list.map((s) => s.id)]), [['UPSC', [1, 3]], ['SSC', [2]]])
})
