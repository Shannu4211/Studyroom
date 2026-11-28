import { useSyncExternalStore } from 'react'
import { serverStatus } from '../api/client'

// A small bar at the top of the screen while the free server is waking up.
// useSyncExternalStore: lets a component follow a value that lives OUTSIDE React (the serverStatus store).
export default function ServerWakeBanner() {
  const waking = useSyncExternalStore(serverStatus.subscribe, serverStatus.isWaking)
  if (!waking) return null
  return (
    <div className="fixed inset-x-0 top-0 z-[60] flex justify-center px-4 pt-2" role="status" aria-live="polite">
      <div className="flex items-center gap-2 rounded-full bg-slate-800 px-4 py-2 text-sm text-white shadow-lg">
        <span className="inline-block h-3 w-3 animate-spin rounded-full border-2 border-white/40 border-t-white" aria-hidden="true" />
        Server is waking up… this can take up to a minute.
      </div>
    </div>
  )
}
