import { useCallback, useState } from 'react'
import api, { errorMessage } from '../api/client'
import { useFetch } from '../hooks/useFetch'
import { ErrorBox } from './AuthLayout'

const remindersApi = {
  config: () => api.get('/api/reminders/config').then((r) => r.data),
  settings: (data) => api.patch('/api/reminders/settings', data).then((r) => r.data),
  subscribe: (subscription) => api.post('/api/reminders/subscribe', subscription),
  unsubscribe: (endpoint) => api.post('/api/reminders/unsubscribe', { endpoint }),
  test: () => api.post('/api/reminders/test').then((r) => r.data),
}

// The server's public key comes as base64url text; the browser wants raw bytes.
function keyToBytes(base64url) {
  const padded = (base64url + '='.repeat((4 - (base64url.length % 4)) % 4)).replace(/-/g, '+').replace(/_/g, '/')
  return Uint8Array.from(atob(padded), (c) => c.charCodeAt(0))
}

const pushSupported = () => 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window
// Our own time zone, in minutes from UTC (India = +330). getTimezoneOffset() has the opposite sign.
const myOffset = () => -new Date().getTimezoneOffset()

// Profile section: a daily reminder on this phone / computer.
export default function ReminderSection() {
  const fetcher = useCallback(() => remindersApi.config(), [])
  const { data, setData, loading, error } = useFetch(fetcher)
  const [time, setTime] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [actionError, setActionError] = useState('')

  if (loading || error || !data) return null // the rest of Profile still works
  const shownTime = time || data.time

  async function turnOn() {
    setBusy(true)
    setActionError('')
    setMessage('')
    try {
      if ((await Notification.requestPermission()) !== 'granted') {
        throw new Error('Notifications are blocked. Allow them for this site in your browser settings.')
      }
      const registration = await navigator.serviceWorker.ready
      const subscription = await registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyToBytes(data.public_key) })
      await remindersApi.subscribe(subscription.toJSON())
      setData(await remindersApi.settings({ enabled: true, time: shownTime, tz_offset_minutes: myOffset() }))
      setMessage(`✓ Reminders are on: every day at ${shownTime}.`)
    } catch (err) {
      setActionError(err?.response ? errorMessage(err) : err.message)
    } finally {
      setBusy(false)
    }
  }

  async function turnOffHere() {
    setBusy(true)
    setActionError('')
    try {
      const registration = await navigator.serviceWorker.ready
      const subscription = await registration.pushManager.getSubscription()
      if (subscription) {
        await remindersApi.unsubscribe(subscription.endpoint)
        await subscription.unsubscribe()
      }
      setData(await remindersApi.config())
      setMessage('Reminders are off on this device.')
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  async function saveTime() {
    setActionError('')
    try {
      setData(await remindersApi.settings({ time: shownTime, tz_offset_minutes: myOffset() }))
      setMessage(`✓ Reminder time saved: ${shownTime}.`)
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  async function sendTest() {
    setActionError('')
    try {
      const { sent } = await remindersApi.test()
      setMessage(sent ? `✓ Test sent to ${sent} device${sent === 1 ? '' : 's'}.` : 'No device received it. Turn reminders on here first.')
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  return (
    <section className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5">
      <div>
        <h2 className="font-medium">Daily reminder</h2>
        <p className="mt-1 text-xs text-slate-500">A notification at your chosen time with revisions due, tasks planned and your daily goal.</p>
      </div>
      {!data.available ? (
        <p className="text-sm text-slate-500">Reminders are not set up on the server yet (see the README, &quot;Daily reminders&quot;).</p>
      ) : !pushSupported() ? (
        <p className="text-sm text-slate-500">This browser cannot receive reminders. On iPhone, first install the app (Add to Home Screen) and open it from there.</p>
      ) : (
        <>
          <ErrorBox message={actionError} />
          {message && <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{message}</p>}
          <div className="flex flex-wrap items-center gap-2">
            <label className="text-sm text-slate-700" htmlFor="reminder-time">
              Time
            </label>
            <input id="reminder-time" type="time" value={shownTime} onChange={(e) => setTime(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm" />
            {data.enabled && (
              <button onClick={saveTime} className="rounded-lg px-3 py-2 text-sm text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50">
                Save time
              </button>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            <button onClick={turnOn} disabled={busy} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60">
              {busy ? 'Working…' : 'Turn on for this device'}
            </button>
            {data.devices > 0 && (
              <>
                <button onClick={sendTest} className="rounded-lg px-4 py-2 text-sm text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50">
                  Send a test
                </button>
                <button onClick={turnOffHere} disabled={busy} className="rounded-lg px-4 py-2 text-sm text-red-600 hover:bg-red-50 disabled:opacity-60">
                  Turn off on this device
                </button>
              </>
            )}
          </div>
          <p className="text-xs text-slate-500">
            {data.enabled ? `On · ${data.devices} device${data.devices === 1 ? '' : 's'}` : 'Off'} · Works on the deployed / installed app, not while developing.
          </p>
        </>
      )}
    </section>
  )
}
