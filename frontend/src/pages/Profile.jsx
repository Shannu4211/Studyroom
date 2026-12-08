import { useState } from 'react'
import { errorMessage } from '../api/client'
import { exportApi } from '../api/export'
import { ErrorBox } from '../components/AuthLayout'
import { useAuth } from '../context/AuthContext'
import { saveBlob } from '../utils/download'
import { isInstalled } from '../utils/install'
import InstallAppButton from '../components/InstallAppButton'
import ThemeToggle from '../components/ThemeToggle'
import ReminderSection from '../components/ReminderSection'
import DeleteAccountSection from '../components/DeleteAccountSection'
import DevicesSection from '../components/DevicesSection'
import { formatDuration, GOAL_OPTIONS } from '../utils/timer'

const inputClass =
  'w-full rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100'
const MIN_PASSWORD = 8 // same as the server

// Page: your details and password.
export default function Profile() {
  const { user } = useAuth()
  return (
    <div>
      <h1 className="text-2xl font-semibold">Profile</h1>
      <p className="mt-1 text-sm text-slate-500">{user.email}</p>
      <div className="mt-6 space-y-6">
        <DetailsForm />
        <PasswordForm />
        <DevicesSection />
        <section className="space-y-2 rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="font-medium">Appearance</h2>
          <p className="text-xs text-slate-500">Saved in this browser. "Same as device" follows your phone's or computer's dark mode.</p>
          <ThemeToggle showLabels />
        </section>
        <ReminderSection />
        <DataSection />
        <DeleteAccountSection />
        <InstallSection />
      </div>
    </div>
  )
}

function DetailsForm() {
  const { user, updateProfile } = useAuth()
  const [name, setName] = useState(user.name)
  const [targetExam, setTargetExam] = useState(user.target_exam ?? '')
  const [goal, setGoal] = useState(user.daily_goal_minutes ?? 0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    setSaved(false)
    try {
      await updateProfile({ name, target_exam: targetExam.trim() || null, daily_goal_minutes: goal })
      setSaved(true)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
      <h2 className="font-medium">Your details</h2>
      <ErrorBox message={error} />
      {saved && <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">✓ Saved.</p>}
      <label className="block">
        <span className="mb-1 block text-sm font-medium text-slate-700">Name</span>
        <input value={name} onChange={(e) => setName(e.target.value)} required minLength={2} maxLength={50} className={inputClass} />
      </label>
      <label className="block">
        <span className="mb-1 block text-sm font-medium text-slate-700">Target exam (optional)</span>
        <input value={targetExam} onChange={(e) => setTargetExam(e.target.value)} maxLength={50} placeholder="e.g. UPSC CSE 2027" className={inputClass} />
      </label>
      <label className="block">
        <span className="mb-1 block text-sm font-medium text-slate-700">Daily study goal</span>
        <select value={goal} onChange={(e) => setGoal(Number(e.target.value))} className={inputClass}>
          {/* Keep a goal that isn't in the list (e.g. set elsewhere) as a choice too. */}
          {[...new Set([...GOAL_OPTIONS, goal])].sort((a, b) => a - b).map((m) => (
            <option key={m} value={m}>
              {m === 0 ? 'No goal' : `${formatDuration(m)} a day`}
            </option>
          ))}
        </select>
        <span className="mt-1 block text-xs text-slate-500">
          With a goal, your streak counts only the days you reach it. Study time comes from the focus timer.
        </span>
      </label>
      <div className="flex justify-end">
        <button type="submit" disabled={busy} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60">
          {busy ? 'Saving…' : 'Save details'}
        </button>
      </div>
    </form>
  )
}

function PasswordForm() {
  const { changePassword } = useAuth()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setSaved(false)
    if (next.length < MIN_PASSWORD) return setError(`The new password needs at least ${MIN_PASSWORD} characters.`)
    if (next !== confirm) return setError("The two new passwords don't match.")
    setBusy(true)
    try {
      await changePassword(current, next)
      setCurrent('')
      setNext('')
      setConfirm('')
      setSaved(true)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
      <div>
        <h2 className="font-medium">Change password</h2>
        <p className="mt-1 text-xs text-slate-500">You stay logged in here. Every other phone or laptop is logged out.</p>
      </div>
      <ErrorBox message={error} />
      {saved && <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">✓ Password changed. Other devices are logged out.</p>}
      <label className="block">
        <span className="mb-1 block text-sm font-medium text-slate-700">Current password</span>
        <input type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} required maxLength={128} className={inputClass} />
      </label>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block">
          <span className="mb-1 block text-sm font-medium text-slate-700">New password</span>
          <input type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} required minLength={MIN_PASSWORD} maxLength={128} className={inputClass} />
        </label>
        <label className="block">
          <span className="mb-1 block text-sm font-medium text-slate-700">New password again</span>
          <input type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} required maxLength={128} className={inputClass} />
        </label>
      </div>
      <p className="text-xs text-slate-500">At least {MIN_PASSWORD} characters.</p>
      <div className="flex justify-end">
        <button type="submit" disabled={busy} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60">
          {busy ? 'Changing…' : 'Change password'}
        </button>
      </div>
    </form>
  )
}

// Download a copy of everything you saved (the free database has no automatic backups).
function DataSection() {
  const [busy, setBusy] = useState('') // which download is running
  const [error, setError] = useState('')

  async function run(kind) {
    setBusy(kind)
    setError('')
    try {
      const { blob, filename } = kind === 'all' ? await exportApi.all() : await exportApi.mockTestsCsv()
      saveBlob(blob, filename)
    } catch (err) {
      // A failed file download comes back as a Blob, so read the server's message out of it.
      let message = errorMessage(err)
      const data = err?.response?.data
      if (data instanceof Blob) {
        try {
          message = JSON.parse(await data.text()).detail || message
        } catch {
          // keep the general message
        }
      }
      setError(message)
    } finally {
      setBusy('')
    }
  }

  return (
    <section className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5">
      <div>
        <h2 className="font-medium">Your data</h2>
        <p className="mt-1 text-xs text-slate-500">
          Download a copy of everything you saved. Keep it somewhere safe: the free database has no automatic backups.
        </p>
      </div>
      <ErrorBox message={error} />
      <div className="flex flex-wrap gap-2">
        <button onClick={() => run('all')} disabled={Boolean(busy)} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60">
          {busy === 'all' ? 'Preparing…' : 'Download all my data (JSON)'}
        </button>
        <button onClick={() => run('csv')} disabled={Boolean(busy)} className="rounded-lg px-4 py-2 text-sm text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50 disabled:opacity-60">
          {busy === 'csv' ? 'Preparing…' : 'Mock tests as a spreadsheet (CSV)'}
        </button>
      </div>
    </section>
  )
}

// How to put the app on the phone's home screen.
function InstallSection() {
  if (isInstalled()) {
    return <p className="text-center text-xs text-slate-500">✓ You are using the installed app.</p>
  }
  return (
    <section className="space-y-2 rounded-2xl border border-slate-200 bg-white p-5">
      <h2 className="font-medium">Install the app</h2>
      <p className="text-sm text-slate-600">
        Put Study Room on your home screen: it opens full screen like a normal app and starts faster.
      </p>
      <InstallAppButton className="-ml-2" />
      <ul className="list-disc space-y-1 pl-5 text-xs text-slate-500">
        <li>Android (Chrome): the button above, or menu ⋮ → Install app / Add to Home screen.</li>
        <li>iPhone (Safari): Share button → Add to Home Screen.</li>
        <li>Computer (Chrome / Edge): the install icon at the right end of the address bar.</li>
      </ul>
    </section>
  )
}
