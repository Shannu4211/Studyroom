import { useState } from 'react'
import { useTimer } from '../context/TimerContext'
import { notificationPermission, notificationsSupported } from '../utils/sound'
import { LIMITS } from '../utils/timer'

const AMBIENT = [
  { value: 'off', label: 'Off' },
  { value: 'rain', label: 'Rain' },
  { value: 'brown', label: 'Brown noise (deep rumble)' },
  { value: 'white', label: 'White noise (hiss)' },
]

// The timer settings. They are saved in this browser.
export default function TimerSettings() {
  const { settings, updateSettings, setAmbient, enableNotifications, timer } = useTimer()
  const [notifyMessage, setNotifyMessage] = useState('')
  const supported = notificationsSupported()
  const running = timer.phase !== 'idle'

  async function toggleNotify(checked) {
    setNotifyMessage('')
    if (!checked) return updateSettings({ notify: false })
    const allowed = await enableNotifications()
    if (!allowed) setNotifyMessage('Notifications are blocked. Allow them for this site in your browser settings.')
  }

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5">
      <h2 className="font-medium">Settings</h2>
      <p className="mt-1 text-xs text-slate-500">Saved in this browser. A change applies to the next session.</p>

      <div className="mt-4 grid grid-cols-2 gap-4">
        <MinutesField
          label="Focus (minutes)"
          value={settings.focusMinutes}
          min={LIMITS.focus.min}
          max={LIMITS.focus.max}
          onSave={(n) => updateSettings({ focusMinutes: n })}
        />
        <MinutesField
          label="Break (minutes)"
          value={settings.breakMinutes}
          min={LIMITS.break.min}
          max={LIMITS.break.max}
          onSave={(n) => updateSettings({ breakMinutes: n })}
        />
      </div>
      {running && <p className="mt-2 text-xs text-slate-500">The session that is running now keeps its length.</p>}

      <div className="mt-5 space-y-3 border-t border-slate-100 pt-4">
        <label className="flex items-center gap-3 text-sm">
          <input
            type="checkbox"
            checked={settings.sound}
            onChange={(e) => updateSettings({ sound: e.target.checked })}
            className="h-5 w-5 accent-indigo-600"
          />
          Beep when a session or break ends
        </label>

        <div>
          <label className="flex items-center gap-3 text-sm">
            <input
              type="checkbox"
              checked={settings.notify && notificationPermission() === 'granted'}
              disabled={!supported}
              onChange={(e) => toggleNotify(e.target.checked)}
              className="h-5 w-5 accent-indigo-600"
            />
            Show a notification when I am on another tab
          </label>
          {!supported && <p className="mt-1 text-xs text-slate-500">This browser doesn&apos;t support notifications.</p>}
          {notifyMessage && <p className="mt-1 text-xs text-amber-700">{notifyMessage}</p>}
        </div>
      </div>

      <div className="mt-5 border-t border-slate-100 pt-4">
        <label className="block text-sm font-medium text-slate-700" htmlFor="ambient">
          Background sound
        </label>
        <div className="mt-2 flex flex-wrap items-center gap-3">
          <select
            id="ambient"
            value={settings.ambient}
            onChange={(e) => setAmbient(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500"
          >
            {AMBIENT.map((a) => (
              <option key={a.value} value={a.value}>
                {a.label}
              </option>
            ))}
          </select>
          {settings.ambient !== 'off' && (
            <label className="flex items-center gap-2 text-sm text-slate-600">
              Volume
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={settings.ambientVolume}
                onChange={(e) => updateSettings({ ambientVolume: Number(e.target.value) })}
                aria-label="Background sound volume"
                className="w-32 accent-indigo-600"
              />
            </label>
          )}
        </div>
        <p className="mt-2 text-xs text-slate-500">
          Made in your browser, so nothing is downloaded. It stops if you close the page, and phones may stop it when the screen locks.
        </p>
      </div>
    </section>
  )
}

// A number box. While you type it holds your text; it is checked and saved when you leave the box.
function MinutesField({ label, value, min, max, onSave }) {
  const [text, setText] = useState(String(value))
  const [shownValue, setShownValue] = useState(value)

  // If the saved value changed from outside (e.g. another tab), show the new one.
  if (value !== shownValue) {
    setShownValue(value)
    setText(String(value))
  }

  function commit() {
    const n = Math.round(Number(text))
    if (Number.isFinite(n) && text.trim() !== '') onSave(Math.min(max, Math.max(min, n)))
    // Show what was really saved (or the old value if the text was not a number).
    setText(String(Number.isFinite(n) && text.trim() !== '' ? Math.min(max, Math.max(min, n)) : value))
  }

  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium text-slate-700">{label}</span>
      <input
        type="number"
        inputMode="numeric"
        min={min}
        max={max}
        value={text}
        onChange={(e) => setText(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => e.key === 'Enter' && e.currentTarget.blur()}
        className="w-full rounded-lg border border-slate-300 px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
      />
      <span className="mt-1 block text-xs text-slate-400">
        {min} to {max}
      </span>
    </label>
  )
}
