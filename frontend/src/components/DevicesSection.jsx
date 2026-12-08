import { useState } from 'react'
import { authApi, errorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useFetch } from '../hooks/useFetch'
import { ErrorBox } from './AuthLayout'

// Profile section (update #16): the phones and laptops you are logged in on.
// Lost a phone? Log it out from here.
export default function DevicesSection() {
  const { logoutOthers } = useAuth()
  const { data: devices, loading, error, reload } = useFetch(authApi.sessions)
  const [busy, setBusy] = useState('') // id of the device being logged out, or 'others'
  const [actionError, setActionError] = useState('')
  const [done, setDone] = useState('')

  async function run(key, action, message) {
    setBusy(key)
    setActionError('')
    setDone('')
    try {
      await action()
      setDone(message)
      await reload(true)
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setBusy('')
    }
  }

  const others = (devices || []).filter((d) => !d.current)

  return (
    <section className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5">
      <div>
        <h2 className="font-medium">Devices</h2>
        <p className="mt-1 text-xs text-slate-500">Where you are logged in. Logging a device out takes effect straight away.</p>
      </div>
      <ErrorBox message={error || actionError} />
      {done && <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">✓ {done}</p>}
      {loading ? (
        <p className="text-sm text-slate-500">Loading…</p>
      ) : (
        <ul className="divide-y divide-slate-100">
          {(devices || []).map((d) => (
            <li key={d.id} className="flex items-center justify-between gap-3 py-2">
              <div className="min-w-0">
                <p className="text-sm font-medium">
                  {d.device}
                  {d.current && <span className="ml-2 rounded bg-indigo-50 px-1.5 py-0.5 text-xs text-indigo-700">This device</span>}
                </p>
                <p className="text-xs text-slate-500">
                  Logged in {new Date(d.created_at).toLocaleDateString()} · last used {new Date(d.last_seen_at).toLocaleString()}
                </p>
              </div>
              {!d.current && (
                <button
                  onClick={() => run(d.id, () => authApi.logoutDevice(d.id), `${d.device} was logged out.`)}
                  disabled={Boolean(busy)}
                  className="shrink-0 rounded-lg px-3 py-1.5 text-sm text-red-600 ring-1 ring-red-200 hover:bg-red-50 disabled:opacity-60"
                >
                  {busy === d.id ? 'Logging out…' : 'Log out'}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {/* Also useful when there are old logins from before devices were listed, so it's always shown. */}
      <button
        onClick={() => run('others', logoutOthers, 'Every other device was logged out.')}
        disabled={Boolean(busy)}
        className="rounded-lg px-4 py-2 text-sm text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50 disabled:opacity-60"
      >
        {busy === 'others' ? 'Logging out…' : `Log out all other devices${others.length ? ` (${others.length})` : ''}`}
      </button>
    </section>
  )
}
