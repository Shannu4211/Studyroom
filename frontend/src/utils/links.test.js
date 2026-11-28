// Run with:  npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { CA_CATEGORIES, categoryInfo, RESOURCE_TYPES, typeInfo } from './categories.js'
import { displayHost, guessType, isWebLink } from './links.js'

test('only http and https links with a host count as web links (same rule as the server)', () => {
  assert.equal(isWebLink('https://www.youtube.com/watch?v=1'), true)
  assert.equal(isWebLink('HTTP://Example.com'), true)
  assert.equal(isWebLink('  https://example.com/x  '), true) // spaces around are trimmed
  for (const bad of ['', null, undefined, 'javascript:alert(1)', 'ftp://a.com/x', 'www.example.com', 'http://', 'https://exa mple.com']) {
    assert.equal(isWebLink(bad), false, String(bad))
  }
})

test('the website name shown under a link', () => {
  assert.equal(displayHost('https://www.youtube.com/watch?v=1'), 'youtube.com')
  assert.equal(displayHost('https://pib.gov.in/release/1'), 'pib.gov.in')
  assert.equal(displayHost(''), '')
  assert.equal(displayHost('not a link'), '')
})

test('the type is guessed from the link', () => {
  assert.equal(guessType('https://www.youtube.com/watch?v=1'), 'video')
  assert.equal(guessType('https://youtu.be/abc'), 'video')
  assert.equal(guessType('https://example.com/files/Budget.PDF'), 'pdf')
  assert.equal(guessType('https://www.drishtiias.com/daily-news'), 'website')
  assert.equal(guessType('notalink'), null)
})

test('the lists match the server', () => {
  assert.deepEqual(
    RESOURCE_TYPES.map((t) => t.value).sort(),
    ['book', 'other', 'pdf', 'video', 'website'],
  )
  assert.deepEqual(
    CA_CATEGORIES.map((c) => c.value),
    ['polity', 'economy', 'ir', 'environment', 'sci_tech', 'history_culture', 'geography', 'social', 'security', 'schemes', 'reports', 'awards_sports', 'other'],
  )
  assert.equal(categoryInfo('ir').label, 'International Relations')
  assert.equal(categoryInfo('unknown').value, 'other') // never crashes on an odd value
  assert.equal(typeInfo('unknown').value, 'other')
})
