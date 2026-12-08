import { useState } from 'react'
import { Link } from 'react-router-dom'
import { authApi, errorMessage } from '../api/client'
import { AuthLayout, ErrorBox, Field, SubmitButton } from '../components/AuthLayout'

// Page (no login needed): type your email and get a link to choose a new password.
export default function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [error, setError] = useState('')
  const [sent, setSent] = useState('') // the server's answer, shown after sending
  const [busy, setBusy] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const { detail } = await authApi.forgotPassword(email)
      setSent(detail)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout title="Forgot your password?" subtitle="We'll email you a link to choose a new one">
      {sent ? (
        // The same message is shown whether or not the email has an account (so nobody can check).
        <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{sent}</p>
      ) : (
        <form onSubmit={handleSubmit}>
          <ErrorBox message={error} />
          <Field label="Email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          <SubmitButton busy={busy}>Send reset link</SubmitButton>
        </form>
      )}
      <p className="mt-4 text-center text-sm text-slate-500">
        <Link to="/login" className="font-medium text-indigo-600 hover:underline">
          Back to log in
        </Link>
      </p>
    </AuthLayout>
  )
}
