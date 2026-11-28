import { useEffect, useState } from 'react'

// Shown while a list is loading.
export function LoadingState({ text = 'Loading…' }) {
  // If loading takes long, the free server is probably waking up. Tell the user.
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), 4000)
    return () => clearTimeout(timer) // cleanup: runs when this component disappears
  }, [])

  return (
    <div className="py-10 text-center text-slate-500">
      <p>{text}</p>
      {slow && <p className="mt-1 text-sm">Server is waking up… this can take up to a minute.</p>}
    </div>
  )
}

// Shown when loading failed. The button lets the user retry.
export function ErrorState({ message, onRetry }) {
  return (
    <div className="rounded-2xl border border-red-200 bg-red-50 px-4 py-6 text-center">
      <p className="text-sm text-red-700">{message}</p>
      {onRetry && (
        <button
          onClick={() => onRetry()}
          className="mt-3 rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-red-700 ring-1 ring-red-200 hover:bg-red-100"
        >
          Try again
        </button>
      )}
    </div>
  )
}

// Shown when a list has no items yet.
export function EmptyState({ title, hint }) {
  return (
    <div className="rounded-2xl border border-dashed border-slate-300 px-4 py-10 text-center">
      <p className="font-medium text-slate-700">{title}</p>
      {hint && <p className="mt-1 text-sm text-slate-500">{hint}</p>}
    </div>
  )
}
