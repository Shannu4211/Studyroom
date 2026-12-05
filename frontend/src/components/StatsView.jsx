import { useCallback, useState } from 'react'
import { statsApi } from '../api/study'
import { useTimer } from '../context/TimerContext'
import { useFetch } from '../hooks/useFetch'
import { todayISO } from '../utils/dates'
import { formatDuration } from '../utils/timer'
import { BarList, DayBars } from './Charts'
import SessionList from './SessionList'
import { ErrorState, LoadingState } from './StateViews'

const RANGES = [
  { value: 'week', label: 'This week' },
  { value: '30d', label: 'Last 30 days' },
  { value: 'all', label: 'All time' },
]

// The "Stats" tab: numbers, a 7-day chart, time per subject, and the recent sessions.
export default function StatsView() {
  const { savedVersion } = useTimer() // goes up when a session is saved, so the numbers refresh by themselves
  const [today] = useState(todayISO) // we send today's date ourselves, because the server runs on UTC
  const [range, setRange] = useState('week')

  const fetcher = useCallback(() => statsApi.get(today, range), [today, range])
  const { data, loading, error, reload } = useFetch(fetcher, savedVersion) // load again when a session is saved

  if (loading && !data) return <LoadingState text="Loading your stats…" />
  if (error && !data) return <ErrorState message={error} onRetry={reload} />
  if (!data) return null

  const streakText = data.streak.current === 1 ? '1 day' : `${data.streak.current} days`
  const rows = data.by_subject.map((s) => ({
    key: s.subject_id ?? 'none',
    label: s.subject_name,
    minutes: s.minutes,
    muted: s.subject_id === null,
  }))

  return (
    <div className="space-y-4">
      {error && <ErrorState message={error} onRetry={reload} />}

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatCard label="Today" value={formatDuration(data.today_minutes)} />
        <StatCard label="This week" value={formatDuration(data.week_minutes)} hint="Monday to Sunday" />
        <StatCard
          label="Streak"
          value={`🔥 ${streakText}`}
          hint={
            data.goal_minutes > 0
              ? `Days you reached your ${formatDuration(data.goal_minutes)} goal${data.streak.longest > data.streak.current ? ` · best ${data.streak.longest}` : ''}`
              : data.streak.longest > data.streak.current
                ? `Best: ${data.streak.longest} days`
                : data.streak.current === 0
                  ? 'Study today to start one'
                  : undefined
          }
        />
        <StatCard label="All time" value={formatDuration(data.total_minutes)} />
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="font-medium">Last 7 days</h2>
        <div className="mt-4">
          <DayBars days={data.daily} />
        </div>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-medium">Time per subject</h2>
          <div className="flex rounded-lg bg-slate-100 p-1 text-sm" role="group" aria-label="Period">
            {RANGES.map((r) => (
              <button
                key={r.value}
                onClick={() => setRange(r.value)}
                aria-pressed={range === r.value}
                className={`rounded-md px-3 py-1 ${range === r.value ? 'bg-white font-medium shadow-sm' : 'text-slate-600'}`}
              >
                {r.label}
              </button>
            ))}
          </div>
        </div>
        <div className="mt-4">
          {rows.length === 0 ? (
            <p className="text-sm text-slate-500">No study time in this period yet.</p>
          ) : (
            <BarList rows={rows} />
          )}
        </div>
        <p className="mt-3 text-xs text-slate-500">Choose a topic before you start the timer to see your time per subject.</p>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="font-medium">Recent sessions</h2>
        <div className="mt-2">
          <SessionList version={savedVersion} onChanged={() => reload(true)} />
        </div>
      </section>
    </div>
  )
}

function StatCard({ label, value, hint }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-1 text-xl font-semibold">{value}</p>
      {hint && <p className="mt-0.5 text-xs text-slate-400">{hint}</p>}
    </div>
  )
}
