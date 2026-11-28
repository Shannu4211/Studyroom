import { Link } from 'react-router-dom'

// Shown for an address that doesn't exist in the app.
export default function NotFound() {
  return (
    <div className="py-16 text-center">
      <p className="text-5xl font-semibold text-indigo-600">404</p>
      <h1 className="mt-3 text-xl font-semibold">Page not found</h1>
      <p className="mt-2 text-sm text-slate-500">The link may be old, or the address has a typo.</p>
      <Link to="/" className="mt-6 inline-block rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700">
        Go to Dashboard
      </Link>
    </div>
  )
}
