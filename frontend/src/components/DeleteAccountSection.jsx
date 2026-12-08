import { useState } from 'react'
import { errorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { ErrorBox } from './AuthLayout'

// Profile "danger zone": delete the account and everything in it.
// It needs the password AND the word DELETE, so it can't happen by accident.
export default function DeleteAccountSection() {
  const { deleteAccount } = useAuth()
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await deleteAccount(password, confirm) // on success you are logged out and sent to the login page
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <section className="space-y-3 rounded-2xl border border-red-200 bg-white p-5">
      <div>
        <h2 className="font-medium text-red-700">Delete my account</h2>
        <p className="mt-1 text-xs text-slate-500">
          Deletes your account and everything in it: syllabus, notes, tasks, study time, resources, current affairs, mock tests
          and PYQs. This can&apos;t be undone. Download your data first if you want a copy.
        </p>
      </div>
      {!open ? (
        <button onClick={() => setOpen(true)} className="rounded-lg px-4 py-2 text-sm text-red-600 ring-1 ring-red-200 hover:bg-red-50">
          Delete my account…
        </button>
      ) : (
        <form onSubmit={submit} className="space-y-3">
          <ErrorBox message={error} />
          <label className="block">
            <span className="mb-1 block text-sm font-medium text-slate-700">Your password</span>
            <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required maxLength={128} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-red-400" />
          </label>
          <label className="block">
            <span className="mb-1 block text-sm font-medium text-slate-700">
              Type <b>DELETE</b> to confirm
            </span>
            <input value={confirm} onChange={(e) => setConfirm(e.target.value)} required autoComplete="off" className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-red-400" />
          </label>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setOpen(false)} className="rounded-lg px-4 py-2 text-sm text-slate-600 hover:bg-slate-100">
              Cancel
            </button>
            <button type="submit" disabled={busy || confirm !== 'DELETE' || !password} className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-50">
              {busy ? 'Deleting…' : 'Delete everything'}
            </button>
          </div>
        </form>
      )}
    </section>
  )
}
