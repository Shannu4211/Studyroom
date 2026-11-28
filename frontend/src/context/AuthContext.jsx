import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { authApi, errorMessage, setUnauthorizedHandler, tokenStore } from '../api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [bootError, setBootError] = useState('') // couldn't check the saved login (e.g. server asleep)
  const [notice, setNotice] = useState('') // e.g. "Your session expired", shown on the login page

  // Check the saved token. A sleeping server is NOT a reason to log out: we show an error with "Try again".
  const loadUser = useCallback(async () => {
    if (!tokenStore.get()) {
      setLoading(false)
      return
    }
    setLoading(true)
    setBootError('')
    try {
      setUser(await authApi.me())
    } catch (err) {
      // A 401 clears the token in client.js. Anything else: keep the token and let the user retry.
      if (tokenStore.get()) setBootError(errorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [])

  // On page load, if we have a saved token, fetch the logged-in user.
  useEffect(() => {
    loadUser()
  }, [loadUser])

  // If any request finds the login expired, log out and explain why.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null)
      setBootError('')
      setNotice('Your session expired. Please log in again.')
    })
    return () => setUnauthorizedHandler(null)
  }, [])

  async function login(email, password) {
    const { access_token } = await authApi.login(email, password)
    tokenStore.set(access_token)
    setUser(await authApi.me())
    setNotice('')
    setBootError('')
  }

  async function register(data) {
    await authApi.register(data)
    await login(data.email, data.password)
  }

  function logout() {
    tokenStore.clear()
    setUser(null)
    setBootError('')
  }

  async function updateProfile(data) {
    setUser(await authApi.updateMe(data))
  }

  async function changePassword(currentPassword, newPassword) {
    const { access_token } = await authApi.changePassword(currentPassword, newPassword)
    tokenStore.set(access_token) // the old token no longer works
  }

  return (
    <AuthContext.Provider
      value={{ user, loading, bootError, retryLoad: loadUser, notice, login, register, logout, updateProfile, changePassword }}
    >
      {children}
    </AuthContext.Provider>
  )
}

// eslint-disable-next-line react-refresh/only-export-components
export const useAuth = () => useContext(AuthContext)
