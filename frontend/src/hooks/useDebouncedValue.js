import { useEffect, useState } from 'react'

// Returns `value`, but only after it has stopped changing for `delay` ms.
// Used for the search box: we wait until the user pauses typing, then search.
export function useDebouncedValue(value, delay = 300) {
  const [debounced, setDebounced] = useState(value)

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay)
    // Cleanup: if `value` changes again before the delay ends, cancel the old timer.
    return () => clearTimeout(timer)
  }, [value, delay])

  return debounced
}
