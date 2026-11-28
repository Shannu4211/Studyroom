// Rules for talking to a free server that falls asleep after 15 minutes without visitors.
// Waking up takes ~30–60 seconds, so READ requests are retried for about a minute.
// Saves (POST / PATCH / DELETE) are never retried automatically: if the first try did reach
// the server, a retry could save the same thing twice.

export const RETRY_DELAYS = [1000, 2000, 4000, 8000, 15000, 15000, 15000] // ~60 s in total
export const SLOW_MS = 3000 // a request slower than this shows the "waking up" banner

// Should this failed request be tried again? `attempt` = retries already done.
export function shouldRetry(error, attempt) {
  const method = (error?.config?.method || '').toLowerCase()
  if (method !== 'get' || attempt >= RETRY_DELAYS.length) return false
  if (error.code === 'ERR_CANCELED') return false
  if (!error.response) return true // no answer at all: the server is asleep or unreachable
  return [502, 503, 504].includes(error.response.status) // the host says the app isn't ready yet
}

export function retryDelay(attempt) {
  return RETRY_DELAYS[Math.min(attempt, RETRY_DELAYS.length - 1)]
}

// A 401 on a request that carried a token means the login has expired (or the password was
// changed on another device). The login request itself is not counted: a 401 there is a wrong password.
export function isSessionExpired(error, hadToken) {
  const url = String(error?.config?.url || '')
  return Boolean(hadToken) && error?.response?.status === 401 && !url.endsWith('/api/auth/login')
}

// A tiny store that says whether the server seems to be waking up. Components subscribe to it
// with React's useSyncExternalStore (see ServerWakeBanner.jsx).
export function createServerStatus() {
  let slow = 0 // requests that are taking long
  let waiting = 0 // requests waiting to be retried
  const listeners = new Set()
  const notify = () => listeners.forEach((fn) => fn())
  return {
    subscribe(fn) {
      listeners.add(fn)
      return () => listeners.delete(fn)
    },
    isWaking: () => slow + waiting > 0,
    slowStarted: () => {
      slow += 1
      notify()
    },
    slowEnded: () => {
      slow = Math.max(0, slow - 1)
      notify()
    },
    retryWaitStarted: () => {
      waiting += 1
      notify()
    },
    retryWaitEnded: () => {
      waiting = Math.max(0, waiting - 1)
      notify()
    },
  }
}
