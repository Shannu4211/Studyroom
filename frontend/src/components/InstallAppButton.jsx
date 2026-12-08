import { useSyncExternalStore } from 'react'
import { installPrompt } from '../utils/install'

// Shows "Install app" only when the browser allows installing (Chrome on Android and desktop).
// useSyncExternalStore: follow a value that lives outside React (the saved install prompt).
export default function InstallAppButton({ className = '' }) {
  const canInstall = useSyncExternalStore(installPrompt.subscribe, installPrompt.canInstall)
  if (!canInstall) return null
  return (
    <button onClick={() => installPrompt.show()} className={`rounded-lg px-2 py-1 text-sm text-indigo-700 hover:bg-indigo-50 ${className}`}>
      📲 Install app
    </button>
  )
}
