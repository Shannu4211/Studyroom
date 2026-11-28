// Dates from the API are plain "YYYY-MM-DD" strings.
// We build them as LOCAL dates so the day doesn't shift with time zones.
function parseDay(value) {
  const [y, m, d] = value.split('-').map(Number)
  return new Date(y, m - 1, d)
}

const pad = (n) => String(n).padStart(2, '0')

// A JavaScript Date -> "YYYY-MM-DD" (in the user's own time zone)
export function toISO(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

// Today's date as the user sees it. We send this to the server, because the server runs on UTC.
export function todayISO() {
  return toISO(new Date())
}

// "2027-03-10" + 1 -> "2027-03-11"
export function addDays(value, days) {
  const d = parseDay(value)
  d.setDate(d.getDate() + days)
  return toISO(d)
}

// Whole days from one date to another: daysBetween("2027-03-10", "2027-03-13") = 3 (negative if earlier)
export function daysBetween(from, to) {
  return Math.round((parseDay(to) - parseDay(from)) / 86400000) // round: a day can be 23 or 25 hours with summer time
}

// The Monday of the week that contains this date.
export function weekStart(value) {
  const d = parseDay(value)
  d.setDate(d.getDate() - ((d.getDay() + 6) % 7)) // getDay(): Sunday = 0, so Monday needs 0 days back
  return toISO(d)
}

// Is this a real "YYYY-MM-DD" date? (used for dates typed into the address bar)
export function isISODate(value) {
  return /^\d{4}-\d{2}-\d{2}$/.test(value || '') && toISO(parseDay(value)) === value
}

export function formatDay(value) {
  return parseDay(value).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
}

// "3 Nov"
export function formatShort(value) {
  return parseDay(value).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })
}

// "Wednesday, 10 Mar"
export function formatDayLong(value) {
  return parseDay(value).toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'short' })
}

// "Wed"
export function weekdayShort(value) {
  return parseDay(value).toLocaleDateString('en-IN', { weekday: 'short' })
}

export function dayOfMonth(value) {
  return parseDay(value).getDate()
}

// "Just now", "5 min ago", "3 h ago", "Yesterday" or a date. Input: an ISO date-time from the API.
export function timeAgo(iso) {
  const then = new Date(iso)
  const minutes = Math.floor((Date.now() - then) / 60000)
  if (minutes < 1) return 'Just now'
  if (minutes < 60) return `${minutes} min ago`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} h ago`
  if (hours < 48) return 'Yesterday'
  return then.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
}

// Whole days from today until the date. Negative = already passed.
export function daysLeft(value) {
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  return Math.round((parseDay(value) - today) / 86400000)
}

export function daysLeftText(value) {
  const n = daysLeft(value)
  if (n > 1) return `${n} days left`
  if (n === 1) return '1 day left'
  if (n === 0) return 'Today!'
  return 'Date passed'
}
