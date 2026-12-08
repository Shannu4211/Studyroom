import { useSyncExternalStore } from 'react'
import { getTheme, setTheme, subscribeTheme } from '../utils/theme'

const OPTIONS = [
  { value: 'light', icon: '☀️', label: 'Light' },
  { value: 'system', icon: '🖥️', label: 'Same as device' },
  { value: 'dark', icon: '🌙', label: 'Dark' },
]

// Three small buttons: light, same as the device, dark.
// useSyncExternalStore: follow the saved choice, which lives outside React (utils/theme.js).
export default function ThemeToggle({ showLabels = false }) {
  const current = useSyncExternalStore(subscribeTheme, getTheme)
  return (
    <div className="inline-flex rounded-lg bg-slate-100 p-0.5 text-sm" role="group" aria-label="Colour theme">
      {OPTIONS.map((o) => (
        <button
          key={o.value}
          onClick={() => setTheme(o.value)}
          aria-pressed={current === o.value}
          title={o.label}
          className={`rounded-md px-2 py-1 ${current === o.value ? 'bg-white shadow-sm' : 'opacity-70 hover:opacity-100'}`}
        >
          <span aria-hidden="true">{o.icon}</span>
          {showLabels ? <span className="ml-1">{o.label}</span> : <span className="sr-only">{o.label}</span>}
        </button>
      ))}
    </div>
  )
}
