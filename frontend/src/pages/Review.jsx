import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../api/client'
import { DayBars } from '../components/Charts'
import { ErrorState, LoadingState } from '../components/StateViews'
import { useFetch } from '../hooks/useFetch'
import { addDays, formatShort, todayISO, weekStart } from '../utils/dates'
import { formatDuration } from '../utils/timer'

// Page: a summary of one week (Monday to Sunday). Use the arrows to look at earlier weeks.
export default function Review() {
  const [today] = useState(todayISO)
  const [monday, setMonday] = useState(() => weekStart(todayISO()))
  const fetcher = useCallback(() => api.get('/api/review/week', { params: { today, date: monday } }).then((r) => r.data), [today, monday])
  const { data, loading, error, reload } = useFetch(fetcher)
  const isThisWeek = monday === weekStart(today)

  return (
    <div>
      <h1 className="text-2xl font-semibold">Weekly review</h1>
      <p className="mt-1 text-sm text-slate-500">How your week went. A good habit for Sunday evening.</p>

      <div className="mt-6 flex items-center gap-2">
        <button onClick={() => setMonday(addDays(monday, -7))} aria-label="Previous week" className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 hover:bg-slate-50">
          ←
        </button>
        <h2 className="min-w-0 flex-1 text-center text-lg font-medium">
          {formatShort(monday)} – {formatShort(addDays(monday, 6))}
          {isThisWeek && <span className="ml-2 rounded-full bg-indigo-100 px-2 py-0.5 align-middle text-xs text-indigo-700">This week</span>}
        </h2>
        <button onClick={() => setMonday(addDays(monday, 7))} disabled={isThisWeek} aria-label="Next week" className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 hover:bg-slate-50 disabled:opacity-40">
          →
        </button>
      </div>

      <div className="mt-4 space-y-4">
        {loading && !data && <LoadingState text="Adding up your week…" />}
        {error && <ErrorState message={error} onRetry={reload} />}
        {data && (
          <>
            <section className="rounded-2xl border border-slate-200 bg-white p-5">
              <div className="flex flex-wrap items-end justify-between gap-3">
                <div>
                  <p className="text-sm text-slate-500">Study time</p>
                  <p className="text-3xl font-semibold text-indigo-600">{formatDuration(data.study_minutes)}</p>
                </div>
                <Change now={data.study_minutes} before={data.study_minutes_previous_week} format={formatDuration} />
              </div>
              <p className="mt-1 text-sm text-slate-600">
                Studied on {data.days_studied} of 7 days
                {data.goal_minutes > 0 && ` · goal (${formatDuration(data.goal_minutes)}) reached on ${data.days_goal_met} days`}
              </p>
              <div className="mt-4">
                <DayBars days={data.daily} compact />
              </div>
            </section>

            <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
              <Stat label="Tasks done" value={`${data.tasks_done} / ${data.tasks_total}`} link="/planner?view=week" />
              <Stat label="Topics finished" value={data.topics_finished} link="/syllabus" />
              <Stat label="Revisions overdue" value={data.revisions_overdue} link="/revision" warn={data.revisions_overdue > 0} />
              <Stat label="Revisions due this week" value={data.revisions_due_this_week} link="/revision" />
              <Stat label="Notes written" value={data.notes_written} link="/notes" />
              <Stat label="Current affairs added" value={data.current_affairs_added} link="/current-affairs" />
              <Stat label="PYQs added" value={data.pyqs_added} link="/pyqs" />
              <Stat
                label="Mock tests"
                value={data.mock_tests ? `${data.mock_tests} · avg ${data.mock_average_percent}%` : '0'}
                hint={data.mock_average_previous_week !== null && data.mock_average_percent !== null ? `Last week avg ${data.mock_average_previous_week}%` : undefined}
                link="/mock-tests"
              />
            </div>
          </>
        )}
      </div>
    </div>
  )
}

function Change({ now, before, format }) {
  if (!before && !now) return null
  const diff = now - before
  const text = diff === 0 ? 'Same as last week' : `${diff > 0 ? '▲' : '▼'} ${format(Math.abs(diff))} vs last week`
  return <p className={`text-sm ${diff > 0 ? 'text-emerald-700' : diff < 0 ? 'text-amber-700' : 'text-slate-500'}`}>{text}</p>
}

function Stat({ label, value, hint, link, warn = false }) {
  return (
    <Link to={link} className={`block rounded-2xl border bg-white p-4 hover:bg-slate-50 ${warn ? 'border-amber-200' : 'border-slate-200'}`}>
      <p className="text-sm text-slate-500">{label}</p>
      <p className={`mt-1 text-xl font-semibold ${warn ? 'text-amber-700' : ''}`}>{value}</p>
      {hint && <p className="mt-0.5 text-xs text-slate-400">{hint}</p>}
    </Link>
  )
}
