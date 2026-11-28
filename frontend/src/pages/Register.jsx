import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { errorMessage } from '../api/client'
import { AuthLayout, ErrorBox, Field, SubmitButton } from '../components/AuthLayout'

export default function Register() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ name: '', email: '', password: '', target_exam: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const update = (key) => (e) => setForm({ ...form, [key]: e.target.value })

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await register({ ...form, target_exam: form.target_exam || null })
      navigate('/')
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout title="Create your study room" subtitle="All your preparation in one place">
      <form onSubmit={handleSubmit}>
        <ErrorBox message={error} />
        <Field label="Name" required minLength={2} value={form.name} onChange={update('name')} />
        <Field label="Email" type="email" required value={form.email} onChange={update('email')} />
        <Field
          label="Password (at least 8 characters)"
          type="password"
          autoComplete="new-password"
          required
          minLength={8}
          maxLength={128}
          value={form.password}
          onChange={update('password')}
        />
        <Field
          label="Target exam (optional)"
          placeholder="e.g. UPSC CSE 2027, TSPSC Group 2"
          value={form.target_exam}
          onChange={update('target_exam')}
        />
        <SubmitButton busy={busy}>Create account</SubmitButton>
      </form>
      <p className="mt-4 text-center text-sm text-slate-500">
        Already have an account?{' '}
        <Link to="/login" className="font-medium text-indigo-600 hover:underline">
          Log in
        </Link>
      </p>
    </AuthLayout>
  )
}
