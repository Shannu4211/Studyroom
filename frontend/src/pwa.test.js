// Run with:  npm test. Checks the "install as an app" files are complete and valid.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'

const publicFile = (name) => new URL(`../public/${name}`, import.meta.url)

// Width and height from a PNG's header (bytes 16-23).
function pngSize(name) {
  const bytes = readFileSync(publicFile(name))
  assert.deepEqual([...bytes.subarray(0, 8)], [137, 80, 78, 71, 13, 10, 26, 10], `${name} is not a PNG`)
  return [bytes.readUInt32BE(16), bytes.readUInt32BE(20)]
}

test('the manifest is valid and its icons exist with the right sizes', () => {
  const manifest = JSON.parse(readFileSync(publicFile('manifest.webmanifest'), 'utf8'))
  assert.equal(manifest.display, 'standalone')
  assert.equal(manifest.start_url, '/')
  assert.ok(manifest.name && manifest.short_name)
  const sizes = manifest.icons.map((icon) => icon.sizes)
  assert.ok(sizes.includes('192x192') && sizes.includes('512x512')) // what browsers need to offer "Install"
  assert.ok(manifest.icons.some((icon) => icon.purpose === 'maskable'))
  for (const icon of manifest.icons) {
    const [w, h] = pngSize(icon.src.slice(1))
    assert.equal(`${w}x${h}`, icon.sizes, icon.src)
  }
  assert.deepEqual(pngSize('icons/apple-touch-icon.png'), [180, 180])
})

test('the service worker never touches API calls or other sites', () => {
  const sw = readFileSync(publicFile('sw.js'), 'utf8')
  assert.match(sw, /url\.origin !== self\.location\.origin\) return/)
  assert.match(sw, /request\.method !== 'GET'\) return/)
})

test('the page links the manifest and icons', () => {
  const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8')
  assert.match(html, /rel="manifest" href="\/manifest\.webmanifest"/)
  assert.match(html, /rel="apple-touch-icon"/)
  assert.match(html, /name="theme-color"/)
})
