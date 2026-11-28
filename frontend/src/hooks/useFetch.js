import { useCallback, useEffect, useState } from 'react'
import { errorMessage } from '../api/client'

// A custom hook = a function that starts with "use" and can use other hooks.
// This one loads data from the API and tracks loading / error for us,
// so every page doesn't have to repeat the same code.
//
// IMPORTANT: `fetcher` must keep the same identity between renders.
// Pass a function defined outside the component, or wrap it in useCallback.
//
// `refreshKey` is optional: load again whenever this value changes (e.g. a counter that goes up
// when something was saved elsewhere).
export function useFetch(fetcher, refreshKey = 0) {
  // useState: values React remembers between renders. Changing them re-renders the page.
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // useCallback: keeps the same function between renders (unless `fetcher` changes).
  // silent = true reloads in the background without showing the loading spinner.
  const load = useCallback(
    async (silent = false) => {
      if (!silent) setLoading(true)
      setError('')
      try {
        setData(await fetcher())
      } catch (err) {
        setError(errorMessage(err))
      } finally {
        setLoading(false)
      }
    },
    [fetcher],
  )

  // useEffect: runs code after the page renders. Here it loads data on first show,
  // and again whenever `load` changes (which happens when `fetcher` changes) or `refreshKey` changes.
  useEffect(() => {
    load()
  }, [load, refreshKey])

  return { data, setData, loading, error, reload: load }
}
