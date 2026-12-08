import axios from 'axios'
import { createServerStatus, isSessionExpired, retryDelay, shouldRetry, SLOW_MS } from './retry'

const TOKEN_KEY = 'studyroom_token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

// Is the free server waking up? The banner at the top of the screen listens to this.
export const serverStatus = createServerStatus()

// AuthContext sets this, so an expired login anywhere logs the user out.
let onUnauthorized = null
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn
}

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000',
})

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// Before every request: attach the login token, and start a timer that shows the
// "waking up" banner if the answer takes longer than 3 seconds.
api.interceptors.request.use((config) => {
  const token = tokenStore.get()
  if (token) config.headers.Authorization = `Bearer ${token}`
  const meta = { ...(config.metadata || {}), hadToken: Boolean(token), slow: false }
  meta.slowTimer = setTimeout(() => {
    meta.slow = true
    serverStatus.slowStarted()
  }, SLOW_MS)
  config.metadata = meta
  return config
})

// The request is finished (answer or error): stop its "slow" timer.
function settle(config) {
  const meta = config?.metadata
  if (!meta) return
  clearTimeout(meta.slowTimer)
  if (meta.slow) {
    meta.slow = false
    serverStatus.slowEnded()
  }
}

api.interceptors.response.use(
  (response) => {
    settle(response.config)
    return response
  },
  async (error) => {
    const config = error.config
    settle(config)

    // Reads are retried while the server wakes up (see retry.js for the rules).
    const attempt = config?.metadata?.retries ?? 0
    if (shouldRetry(error, attempt)) {
      config.metadata.retries = attempt + 1
      serverStatus.retryWaitStarted()
      try {
        await sleep(retryDelay(attempt))
      } finally {
        serverStatus.retryWaitEnded()
      }
      return api(config)
    }

    if (isSessionExpired(error, config?.metadata?.hadToken)) {
      tokenStore.clear()
      onUnauthorized?.()
    }
    return Promise.reject(error)
  },
)

// Turn FastAPI error responses into a readable message.
export function errorMessage(err) {
  const detail = err?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((d) => d.msg.replace(/^Value error, /, '')).join(', ')
  if (!err?.response) return 'Cannot reach the server. It may be waking up — please try again in a minute.'
  if ([502, 503, 504].includes(err.response.status)) return 'The server is waking up. Please try again in a minute.'
  return 'Something went wrong'
}

// Start waking the server as soon as the app opens (the answer itself doesn't matter).
export function pingServer() {
  return api.get('/api/health').catch(() => {})
}

export const authApi = {
  register: (data) => api.post('/api/auth/register', data).then((r) => r.data),
  login: (email, password) => {
    // FastAPI's OAuth2 login expects form data with "username" + "password".
    const form = new URLSearchParams({ username: email, password })
    return api.post('/api/auth/login', form).then((r) => r.data)
  },
  me: () => api.get('/api/auth/me').then((r) => r.data),
  updateMe: (data) => api.patch('/api/auth/me', data).then((r) => r.data), // { name?, target_exam? }
  // Deletes the account and all its data (needs the password and the word DELETE).
  deleteAccount: (password, confirm) => api.post('/api/auth/delete-account', { password, confirm }),
  // Which optional features the server has switched on: { password_reset, reminders }.
  features: () => api.get('/api/auth/features').then((r) => r.data),
  // Forgot password: emails a reset link (the answer is the same whether or not the email exists).
  forgotPassword: (email) => api.post('/api/auth/forgot-password', { email }).then((r) => r.data),
  resetPassword: (token, newPassword) => api.post('/api/auth/reset-password', { token, new_password: newPassword }),
  // Devices you are logged in on.
  sessions: () => api.get('/api/auth/sessions').then((r) => r.data),
  logoutDevice: (id) => api.delete(`/api/auth/sessions/${id}`),
  // The token is passed in, because the app clears its saved copy straight after calling this.
  logout: (token) => api.post('/api/auth/logout', null, { headers: { Authorization: `Bearer ${token}` } }),
  // Returns a NEW token for this device; every other device is logged out.
  logoutOthers: () => api.post('/api/auth/logout-others').then((r) => r.data),
  // Returns a NEW token: the old one (and every other device) stops working.
  changePassword: (currentPassword, newPassword) =>
    api
      .post('/api/auth/change-password', { current_password: currentPassword, new_password: newPassword })
      .then((r) => r.data),
}

export default api
