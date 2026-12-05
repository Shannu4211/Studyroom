import { useState } from 'react'
import { errorMessage } from '../api/client'
import { ErrorBox } from '../components/AuthLayout'
import { useAuth } from '../context/AuthContext'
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
