import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { authApi, errorMessage } from '../api/client'
import { AuthLayout, ErrorBox, Field, SubmitButton } from '../components/AuthLayout'

export default function Login() {
  const { login, notice } = useAuth() // notice: e.g. "Your session expired. Please log in again."
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [canReset, setCanReset] = useState(false) // show "Forgot password?" only if the server can send email

  useEffect(() => {
    authApi
      .features()
      .then((f) => setCanReset(f.password_reset))
      .catch(() => {}) // server asleep: just hide the link
  }, [])

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await login(email, password)
      navigate('/')
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout title="Welcome back" subtitle="Log in to your study room">
      <form onSubmit={handleSubmit}>
        {notice && !error && <p className="mb-4 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">{notice}</p>}
        <ErrorBox message={error} />
        <Field label="Email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        <Field label="Password" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        {canReset && (
          <p className="-mt-2 mb-4 text-right text-sm">
            <Link to="/forgot-password" className="text-indigo-600 hover:underline">
              Forgot password?
            </Link>
          </p>
        )}
        <SubmitButton busy={busy}>Log in</SubmitButton>
      </form>
      <p className="mt-4 text-center text-sm text-slate-500">
        New here?{' '}
        <Link to="/register" className="font-medium text-indigo-600 hover:underline">
          Create an account
        </Link>
      </p>
    </AuthLayout>
  )
}
