// Helpers for web links (resources and current-affairs sources).

// Same rule as the server: only http:// or https:// links with a real host, and no spaces.
export function isWebLink(value) {
  const text = (value || '').trim()
  if (!text || /\s/.test(text)) return false
  try {
    const url = new URL(text)
    return (url.protocol === 'http:' || url.protocol === 'https:') && Boolean(url.hostname)
  } catch {
    return false
  }
}

// "https://www.youtube.com/watch?v=1" -> "youtube.com" (shown under a link so you know where it goes)
export function displayHost(value) {
  if (!value) return ''
  try {
    return new URL(value).hostname.replace(/^www\./i, '')
  } catch {
    return ''
  }
}

// A first guess for a resource's type from its link. The user can always change it.
export function guessType(value) {
  if (!isWebLink(value)) return null
  const url = new URL(value.trim())
  const host = url.hostname.toLowerCase()
  if (/(^|\.)(youtube\.com|youtu\.be|vimeo\.com)$/.test(host)) return 'video'
  if (url.pathname.toLowerCase().endsWith('.pdf')) return 'pdf'
  return 'website'
}
