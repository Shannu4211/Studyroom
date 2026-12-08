import { weekdayShort } from '../utils/dates'
import { formatDuration } from '../utils/timer'

// Two simple charts made with plain boxes (no chart library, so nothing extra to download).

// Short label for above a bar: "45m" or "1.5h"
const shortMinutes = (m) => (m === 0 ? '' : m < 60 ? `${m}m` : `${Math.round(m / 6) / 10}h`)

// Seven columns, one per day.
// Props: days = [{ date: 'YYYY-MM-DD', minutes }] (oldest first, today last)
//        compact = a shorter chart (used on the Dashboard card)
export function DayBars({ days, compact = false }) {
  const max = Math.max(...days.map((d) => d.minutes), 1)
  const summary = days.map((d) => `${weekdayShort(d.date)} ${formatDuration(d.minutes)}`).join(', ')
  return (
    <div role="img" aria-label={`Study time in the last 7 days: ${summary}`} className={`flex items-stretch gap-2 ${compact ? 'h-28' : 'h-44'}`}>
      {days.map((day, index) => {
        const isToday = index === days.length - 1
        const height = day.minutes === 0 ? 0 : Math.max(4, (day.minutes / max) * 100) // a tiny bar still shows
        return (
          <div key={day.date} className="flex flex-1 flex-col items-center justify-end gap-1">
            <span className="h-4 text-xs text-slate-500">{shortMinutes(day.minutes)}</span>
            <div className="flex w-full flex-1 items-end">
              <div
                className={`w-full rounded-t-md ${isToday ? 'bg-indigo-600' : 'bg-indigo-300'} ${day.minutes === 0 ? 'bg-slate-200' : ''}`}
                style={{ height: day.minutes === 0 ? '2px' : `${height}%` }}
              />
            </div>
            <span className={`text-xs ${isToday ? 'font-medium text-slate-800' : 'text-slate-500'}`}>{weekdayShort(day.date)}</span>
          </div>
        )
      })}
    </div>
  )
}

// A bar for each row, longest first.
// Props: rows = [{ key, label, minutes, muted? }]
export function BarList({ rows }) {
  const max = Math.max(...rows.map((r) => r.minutes), 1)
  return (
    <ul className="space-y-3">
      {rows.map((row) => (
        <li key={row.key}>
          <div className="flex items-baseline justify-between gap-3 text-sm">
            <span className={`min-w-0 truncate ${row.muted ? 'text-slate-500' : 'font-medium'}`}>{row.label}</span>
            <span className="shrink-0 text-slate-600">{formatDuration(row.minutes)}</span>
          </div>
          <div className="mt-1 h-2 overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
            <div
              className={`h-full rounded-full ${row.muted ? 'bg-slate-300' : 'bg-indigo-500'}`}
              style={{ width: `${(row.minutes / max) * 100}%` }}
            />
          </div>
        </li>
      ))}
    </ul>
  )
}
