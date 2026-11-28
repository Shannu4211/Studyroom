import { Component } from 'react'

// If a page crashes while drawing, React would show a blank screen. An error boundary catches the
// crash and shows a friendly message instead. (This is the one place React still needs a class component.)
export default class ErrorBoundary extends Component {
  state = { error: null }

  // Called by React when something inside crashes: remember the error, so render() shows the message.
  static getDerivedStateFromError(error) {
    return { error }
  }

  componentDidCatch(error, info) {
    console.error('Page crashed:', error, info.componentStack)
  }

  render() {
    if (!this.state.error) return this.props.children
    return (
      <div className="mx-auto max-w-md px-4 py-16 text-center">
        <p className="text-4xl" aria-hidden="true">
          😵
        </p>
        <h1 className="mt-3 text-xl font-semibold">Something went wrong</h1>
        <p className="mt-2 text-sm text-slate-500">
          This page ran into a problem. Your saved data is safe. Reloading usually fixes it (for example after the app was updated).
        </p>
        <div className="mt-6 flex justify-center gap-2">
          <button onClick={() => window.location.reload()} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700">
            Reload
          </button>
          <button onClick={() => window.location.assign('/')} className="rounded-lg px-4 py-2 text-sm text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50">
            Go to Dashboard
          </button>
        </div>
      </div>
    )
  }
}
