import { Navigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { ErrorState, LoadingState } from './StateViews'

export default function ProtectedRoute({ children }) {
  const { user, loading, bootError, retryLoad, logout } = useAuth()
  if (loading) {
    return (
      <div className="grid min-h-screen place-items-center px-4">
        <LoadingState text="Opening your study room…" />
      </div>
    )
  }
  // The saved login couldn't be checked (server asleep / offline). Don't log out: offer a retry.
  if (bootError) {
    return (
      <div className="grid min-h-screen place-items-center px-4">
        <div className="w-full max-w-sm space-y-3 text-center">
          <ErrorState message={bootError} onRetry={retryLoad} />
          <button onClick={logout} className="text-sm text-slate-500 hover:underline">
            Log out instead
          </button>
        </div>
      </div>
    )
  }
  return user ? children : <Navigate to="/login" replace />
}
