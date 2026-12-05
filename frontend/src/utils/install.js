// "Install app" support. Chrome (Android, desktop) fires `beforeinstallprompt` once, often before the
// user has even logged in, so we catch it as soon as the app starts and keep it until the button is used.
let deferredPrompt = null
const listeners = new Set()
const notify = () => listeners.forEach((fn) => fn())

if (typeof window !== 'undefined') {
  window.addEventListener('beforeinstallprompt', (event) => {
    event.preventDefault() // don't show Chrome's own banner; we show a calm button instead
    deferredPrompt = event
    notify()
  })
  window.addEventListener('appinstalled', () => {
    deferredPrompt = null
    notify()
  })
}

export const installPrompt = {
  subscribe(fn) {
    listeners.add(fn)
    return () => listeners.delete(fn)
  },
  canInstall: () => deferredPrompt !== null,
  async show() {
    if (!deferredPrompt) return false
    const event = deferredPrompt
    deferredPrompt = null
    notify()
    event.prompt()
    const choice = await event.userChoice
    return choice.outcome === 'accepted'
  },
}

// Already running as an installed app?
export function isInstalled() {
  return typeof window !== 'undefined' && (window.matchMedia?.('(display-mode: standalone)').matches || window.navigator.standalone === true)
}
