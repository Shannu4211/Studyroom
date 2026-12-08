import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import { errorMessage } from '../api/client'
import { revisionsApi } from '../api/revisions'
import { syllabusApi } from '../api/syllabus'
import { ErrorBox } from '../components/AuthLayout'
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews'
import { useFetch } from '../hooks/useFetch'
import { formatShort, todayISO, weekdayShort } from '../utils/dates'
import { dueLabel, stageLabel } from '../utils/revision'

const WINDOWS = [7, 14, 30, 90] // how many days ahead "Upcoming" looks

// Page: the revision planner (spaced repetition).
// A topic you mark as done comes back after 1 day, then 7, 30 and 90 days.
export default function Revision() {
  const [today] = useState(todayISO) // our own date: the server runs on UTC
  const [days, setDays] = useState(14)
  const [examId, setExamId] = useState('')

  // The list is reloaded whenever the window or the exam filter changes (they are in useCallback's list).
  const fetcher = useCallback(() => revisionsApi.list(today, days, examId), [today, days, examId])
  const { data, setData, loading, error, reload } = useFetch(fetcher)
  const exams = useFetch(syllabusApi.listExams) // only for the exam filter

  const [busyId, setBusyId] = useState(null) // the topic whose "Done" is being saved
  const [scheduling, setScheduling] = useState(false)
  const [notice, setNotice] = useState('')
  const [actionError, setActionError] = useState('')

  async function markDone(item) {
    setBusyId(item.topic_id)
    setActionError('')
    setNotice('')
    try {
      const result = await revisionsApi.done(item.topic_id, today)
      // Take the topic off the screen at once. The quiet reload then shows it where it belongs now.
      const drop = (list) => list.filter((i) => i.topic_id !== item.topic_id)
      setData((d) => ({
        ...d,
        overdue: drop(d.overdue),
        due_today: drop(d.due_today),
        upcoming: drop(d.upcoming),
        fully_revised: d.fully_revised + (result.fully_revised ? 1 : 0),
      }))
      setNotice(
        result.fully_revised
          ? `🎉 All ${item.total_revisions} revisions of "${item.topic_name}" are done!`
          : `✓ "${item.topic_name}" revised. Next revision: ${weekdayShort(result.next_revision_at)} ${formatShort(result.next_revision_at)}.`,
      )
      reload(true) // true = refresh quietly, no spinner
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setBusyId(null)
    }
  }

  // "Tomorrow" / "+3 days": move the revision without doing it.
  async function postpone(item, days) {
    setBusyId(item.topic_id)
    setActionError('')
    setNotice('')
    try {
      const result = await revisionsApi.postpone(item.topic_id, today, days)
      const drop = (list) => list.filter((i) => i.topic_id !== item.topic_id)
      setData((d) => ({ ...d, overdue: drop(d.overdue), due_today: drop(d.due_today), upcoming: drop(d.upcoming) }))
      setNotice(`Moved "${item.topic_name}" to ${weekdayShort(result.next_revision_at)} ${formatShort(result.next_revision_at)}.`)
      reload(true)
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setBusyId(null)
    }
  }

  async function scheduleExisting() {
    setScheduling(true)
    setActionError('')
    setNotice('')
    try {
      const { scheduled } = await revisionsApi.scheduleExisting(today, examId)
      setNotice(`Scheduled ${scheduled} ${scheduled === 1 ? 'topic' : 'topics'}. The first revision is tomorrow.`)
      reload(true)
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setScheduling(false)
    }
  }

  const nothingListed = data && data.overdue.length + data.due_today.length + data.upcoming.length === 0

  return (
    <div>
      <h1 className="text-2xl font-semibold">Revision</h1>
      <p className="mt-1 text-sm text-slate-500">Finished topics come back for revision after 1, 7, 30 and 90 days.</p>

      {/* Filters */}
      <div className="mt-6 flex flex-wrap gap-2">
        {exams.data?.length > 1 && (
          <select
            value={examId}
            onChange={(e) => setExamId(e.target.value)}
            aria-label="Exam"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500"
          >
            <option value="">All exams</option>
            {exams.data.map((exam) => (
              <option key={exam.id} value={exam.id}>
                {exam.name}
              </option>
            ))}
          </select>
        )}
        <select
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
          aria-label="How far ahead to show"
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500"
        >
          {WINDOWS.map((n) => (
            <option key={n} value={n}>
              Upcoming: next {n} days
            </option>
          ))}
        </select>
      </div>

      <div className="mt-4 space-y-4">
        <ErrorBox message={actionError} />
        {notice && (
          <p className="rounded-xl bg-emerald-50 px-4 py-3 text-sm text-emerald-800" role="status">
            {notice}
          </p>
        )}

        {loading && !data && <LoadingState text="Loading your revisions…" />}
        {error && !data && <ErrorState message={error} onRetry={reload} />}

        {data && (
          <>
            {error && <ErrorState message={error} onRetry={reload} />}

            {/* A short summary */}
            <div className="flex flex-wrap gap-2 text-sm">
              <SummaryChip label="Overdue" value={data.overdue.length} tone={data.overdue.length ? 'warn' : 'plain'} />
              <SummaryChip label="Today" value={data.due_today.length} tone="plain" />
              <SummaryChip label={`Next ${data.days} days`} value={data.upcoming.length} tone="plain" />
              <SummaryChip label="Fully revised" value={data.fully_revised} tone="good" />
            </div>

            {/* Topics finished before the planner existed */}
            {data.unscheduled > 0 && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-sm text-indigo-900">
                <span>
                  {data.unscheduled} finished {data.unscheduled === 1 ? 'topic has' : 'topics have'} no revision date yet.
                </span>
                <button
                  onClick={scheduleExisting}
                  disabled={scheduling}
                  className="rounded-lg bg-indigo-600 px-3 py-1.5 font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
                >
                  {scheduling ? 'Scheduling…' : 'Schedule them'}
                </button>
              </div>
            )}

            {data.truncated && (
              <p className="text-xs text-slate-500">Showing the first 1,000 revisions. Finish some to see the rest.</p>
            )}

            {nothingListed ? (
              <EmptyState
                title="Nothing to revise right now"
                hint={
                  data.later_count > 0
                    ? `${data.later_count} ${data.later_count === 1 ? 'revision is' : 'revisions are'} due after the next ${data.days} days.`
                    : 'Mark topics as done in the Syllabus, and they will come back here when it is time to revise them.'
                }
              />
            ) : (
              <>
                <Section title="Overdue" tone="warn" items={data.overdue} busyId={busyId} onDone={markDone} onPostpone={postpone} />
                <Section
                  title="Due today"
                  tone="today"
                  items={data.due_today}
                  busyId={busyId}
                  onDone={markDone}
                  onPostpone={postpone}
                  emptyText={data.overdue.length === 0 ? 'Nothing due today 🎉' : 'Nothing else due today.'}
                />
                <Section
                  title={`Upcoming (next ${data.days} days)`}
                  tone="later"
                  items={data.upcoming}
                  busyId={busyId}
                  onDone={markDone}
                  footer={data.later_count > 0 ? `+ ${data.later_count} more after that` : null}
                />
              </>
            )}

            {!nothingListed && (
              <p className="text-xs text-slate-500">
                Revised early? You can mark an upcoming one as done too. Not today? Use Tomorrow or +3 days. Next dates are counted from today.{' '}
                <Link to="/syllabus" className="text-indigo-600 hover:underline">
                  Go to Syllabus
                </Link>
              </p>
            )}
          </>
        )}
      </div>
    </div>
  )
}

function SummaryChip({ label, value, tone }) {
  const style = { warn: 'bg-amber-100 text-amber-900', good: 'bg-emerald-50 text-emerald-800', plain: 'bg-slate-100 text-slate-700' }[tone]
  return (
    <span className={`rounded-full px-3 py-1 ${style}`}>
      {label}: <span className="font-semibold">{value}</span>
    </span>
  )
}

// One group of revisions (Overdue / Due today / Upcoming). An empty Overdue group is hidden.
// onPostpone is only given for Overdue and Due today (upcoming ones aren't due yet).
function Section({ title, tone, items, busyId, onDone, onPostpone, emptyText, footer }) {
  if (items.length === 0 && !emptyText) return null
  const border = tone === 'warn' ? 'border-amber-200 bg-amber-50/40' : 'border-slate-200 bg-white'
  return (
    <section className={`rounded-2xl border p-4 ${border}`}>
      <h2 className={`font-medium ${tone === 'warn' ? 'text-amber-900' : ''}`}>
        {title} {items.length > 0 && <span className="text-sm font-normal text-slate-500">({items.length})</span>}
      </h2>
      {items.length === 0 ? (
        <p className="mt-2 text-sm text-slate-500">{emptyText}</p>
      ) : (
        <ul className="mt-1 divide-y divide-slate-100">
          {items.map((item) => (
            <RevisionRow
              key={item.topic_id}
              item={item}
              early={tone === 'later'}
              busy={busyId === item.topic_id}
              onDone={() => onDone(item)}
              onPostpone={onPostpone ? (days) => onPostpone(item, days) : null}
            />
          ))}
        </ul>
      )}
      {footer && <p className="mt-2 text-xs text-slate-500">{footer}</p>}
    </section>
  )
}

function RevisionRow({ item, early, busy, onDone, onPostpone }) {
  const when = item.days > 1 ? `${dueLabel(item.days)} · ${weekdayShort(item.due_date)} ${formatShort(item.due_date)}` : dueLabel(item.days)
  return (
    <li className="flex flex-wrap items-center gap-3 py-3">
      <div className="min-w-0 flex-1">
        <p className="wrap-break-word font-medium">{item.topic_name}</p>
        <Link to={`/syllabus/${item.exam_id}`} className="text-xs text-slate-500 hover:underline">
          {[item.subject_name, item.exam_name].filter(Boolean).join(' · ')}
        </Link>
        <div className="mt-1 flex flex-wrap gap-1.5 text-xs">
          <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-indigo-700">{stageLabel(item.revision_number, item.total_revisions)}</span>
          <span className={`rounded-full px-2 py-0.5 ${item.days < 0 ? 'bg-amber-100 text-amber-900' : 'bg-slate-100 text-slate-600'}`}>{when}</span>
        </div>
      </div>
      {onPostpone && (
        <div className="flex shrink-0 gap-1" role="group" aria-label={`Postpone ${item.topic_name}`}>
          <button onClick={() => onPostpone(1)} disabled={busy} className="rounded-lg px-2 py-2 text-xs text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50 disabled:opacity-60">
            Tomorrow
          </button>
          <button onClick={() => onPostpone(3)} disabled={busy} className="rounded-lg px-2 py-2 text-xs text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50 disabled:opacity-60">
            +3 days
          </button>
        </div>
      )}
      <button
        onClick={onDone}
        disabled={busy}
        aria-label={`Mark the revision of ${item.topic_name} as done`}
        className={`shrink-0 rounded-lg px-3 py-2 text-sm font-medium disabled:opacity-60 ${
          early ? 'border border-slate-300 bg-white text-slate-700 hover:bg-slate-50' : 'bg-indigo-600 text-white hover:bg-indigo-700'
        }`}
      >
        {busy ? 'Saving…' : 'Done ✓'}
      </button>
    </li>
  )
}
