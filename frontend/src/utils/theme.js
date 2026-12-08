// Light / dark mode. The choice is "system" (follow the phone or computer), "light" or "dark".
// It is saved in this browser. public/theme-init.js applies it before the page is drawn.
const KEY = 'studyroom_theme'
export const THEMES = ['system', 'light', 'dark']
const LIGHT_BAR = '#4f46e5' // browser bar colour on phones
const DARK_BAR = '#0b1222'

// The pure rule (tested): should the page be dark?
export function resolveTheme(choice, systemPrefersDark) {
  return choice === 'dark' || (choice !== 'light' && systemPrefersDark)
}

const listeners = new Set()
const media = typeof window !== 'undefined' && window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null

export function getTheme() {
  try {
    const saved = localStorage.getItem(KEY)
    return THEMES.includes(saved) ? saved : 'system'
  } catch {
    return 'system'
  }
}

function apply() {
  const dark = resolveTheme(getTheme(), Boolean(media?.matches))
  document.documentElement.classList.toggle('dark', dark)
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', dark ? DARK_BAR : LIGHT_BAR)
}

export function setTheme(choice) {
  try {
    localStorage.setItem(KEY, choice)
  } catch {
    // storage blocked: the change lasts until the page is closed
  }
  apply()
  listeners.forEach((fn) => fn())
}

export function subscribeTheme(fn) {
  listeners.add(fn)
  return () => listeners.delete(fn)
}

// Follow the phone / computer when it switches between light and dark (e.g. at sunset).
if (typeof window !== 'undefined') {
  media?.addEventListener?.('change', () => {
    if (getTheme() === 'system') apply()
  })
  apply()
}
