import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { authApi, errorMessage } from '../api/client'
import { AuthLayout, ErrorBox, Field, SubmitButton } from '../components/AuthLayout'

const MIN_PASSWORD = 8 // same as the server

// Page (no login needed): opened from the email link (?token=...). Choose a new password.
export default function ResetPassword() {
  const [params] = useSearchParams()
  const token = params.get('token') || ''
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState('')
  const [done, setDone] = useState(false)
  const [busy, setBusy] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    if (password.length < MIN_PASSWORD) return setError(`The new password needs at least ${MIN_PASSWORD} characters.`)
    if (password !== confirm) return setError("The two passwords don't match.")
    setBusy(true)
    try {
      await authApi.resetPassword(token, password)
      setDone(true)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout title="Choose a new password" subtitle="Every device will be logged out">
      {!token ? (
        <ErrorBox message="This link is missing its code. Open the link from the email again, or ask for a new one." />
      ) : done ? (
        <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">✓ Password changed. You can log in with it now.</p>
      ) : (
        <form onSubmit={handleSubmit}>
          <ErrorBox message={error} />
          <Field label="New password" type="password" autoComplete="new-password" required minLength={MIN_PASSWORD} maxLength={128} value={password} onChange={(e) => setPassword(e.target.value)} />
          <Field label="New password again" type="password" autoComplete="new-password" required maxLength={128} value={confirm} onChange={(e) => setConfirm(e.target.value)} />
          <SubmitButton busy={busy}>Save new password</SubmitButton>
        </form>
      )}
      <p className="mt-4 text-center text-sm text-slate-500">
        <Link to="/login" className="font-medium text-indigo-600 hover:underline">
          Go to log in
        </Link>
        {!done && (
          <>
            {' · '}
            <Link to="/forgot-password" className="font-medium text-indigo-600 hover:underline">
              Ask for a new link
            </Link>
          </>
        )}
      </p>
    </AuthLayout>
  )
}
