import { useCallback, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { errorMessage } from '../api/client'
import { tasksApi } from '../api/tasks'
import AddTaskForm from '../components/AddTaskForm'
import { ErrorBox } from '../components/AuthLayout'
import ProgressBar from '../components/ProgressBar'
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews'
import TaskItem from '../components/TaskItem'
import WeekView from '../components/WeekView'
import { useFetch } from '../hooks/useFetch'
import { addDays, formatDayLong, formatShort, isISODate, todayISO, weekStart } from '../utils/dates'
import { sortTasks, taskProgress } from '../utils/tasks'

// Page: the daily planner. Two views: one day (the default) or one week.
// The view and the date live in the address bar (?view=week&date=2027-03-10),
// so the browser's back button works and the page can be bookmarked.
export default function Planner() {
  const [params, setParams] = useSearchParams()
  const today = todayISO() // "today" in the user's own time zone. The server never guesses it.
  const view = params.get('view') === 'week' ? 'week' : 'day'
  const dateParam = params.get('date')
  const date = isISODate(dateParam) ? dateParam : today
  const isToday = date === today

  // The range of days we load: just `date`, or the whole week (Monday to Sunday).
  const from = view === 'week' ? weekStart(date) : date
  const to = view === 'week' ? addDays(from, 6) : date

  // Tasks for the visible range. useCallback keeps `fetcher` stable, so useFetch only reloads when the range changes.
  const fetcher = useCallback(() => tasksApi.list(from, to), [from, to])
  const tasks = useFetch(fetcher)
  const list = tasks.data ?? []

  // Unfinished tasks from earlier days. Only shown at the top of today's Day view.
  const showOverdue = view === 'day' && isToday
  const overdueFetcher = useCallback(() => (showOverdue ? tasksApi.overdue(today) : Promise.resolve([])), [showOverdue, today])
  const overdue = useFetch(overdueFetcher)
  const overdueList = overdue.data ?? []

  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const [moving, setMoving] = useState(false)

  // Change the view and/or the date by changing the address bar.
  function go({ nextView = view, nextDate = date }) {
    const next = new URLSearchParams()
    if (nextView === 'week') next.set('view', 'week')
    if (nextDate !== today) next.set('date', nextDate)
    setParams(next)
    setNotice('')
    setActionError('')
  }

  // ----- changes to the visible list (these update the screen at once, without reloading) -----
  async function addTask(data) {
    setNotice('')
    const task = await tasksApi.create(data) // if this fails, the form shows the error
    tasks.setData((current) => sortTasks([...(current ?? []), task]))
  }

  async function updateTask(task, changes) {
    const updated = await tasksApi.update(task.id, changes)
    const stillVisible = updated.date >= from && updated.date <= to // "YYYY-MM-DD" strings compare like dates
    tasks.setData((current) => {
      const others = (current ?? []).filter((t) => t.id !== updated.id)
      return sortTasks(stillVisible ? [...others, updated] : others)
    })
    return updated
  }

  async function toggleTask(task) {
    setActionError('')
    try {
      await updateTask(task, { done: !task.done })
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  async function removeTask(task) {
    setActionError('')
    try {
      await tasksApi.remove(task.id)
      tasks.setData((current) => (current ?? []).filter((t) => t.id !== task.id))
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  // ----- the same actions for the Overdue list: reload both lists afterwards -----
  async function updateOverdueTask(task, changes) {
    await tasksApi.update(task.id, changes)
    tasks.reload(true) // true = refresh quietly, no spinner
    overdue.reload(true)
  }

  async function toggleOverdueTask(task) {
    setActionError('')
    try {
      await updateOverdueTask(task, { done: !task.done })
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  async function removeOverdueTask(task) {
    setActionError('')
    try {
      await tasksApi.remove(task.id)
      overdue.reload(true)
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  // Move every unfinished task up to `upTo` onto the day `target`.
  async function moveUnfinished(upTo, target, label) {
    setMoving(true)
    setActionError('')
    setNotice('')
    try {
      const { moved } = await tasksApi.moveUnfinished(upTo, target)
      setNotice(moved === 0 ? 'Nothing to move.' : `Moved ${moved} ${moved === 1 ? 'task' : 'tasks'} to ${label}.`)
      tasks.reload(true)
      overdue.reload(true)
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setMoving(false)
    }
  }

  const unfinishedCount = list.filter((t) => !t.done).length
  const nextDay = addDays(date, 1)

  return (
    <div>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Planner</h1>
          <p className="mt-1 text-sm text-slate-500">Plan your study, one day at a time.</p>
        </div>
        <div className="flex rounded-lg bg-slate-100 p-1 text-sm" role="group" aria-label="View">
          {['day', 'week'].map((v) => (
            <button
              key={v}
              onClick={() => go({ nextView: v })}
              aria-pressed={view === v}
              className={`rounded-md px-4 py-1.5 capitalize ${view === v ? 'bg-white font-medium shadow-sm' : 'text-slate-600'}`}
            >
              {v}
            </button>
          ))}
        </div>
      </div>

      {/* Previous / next */}
      <div className="mt-6 flex items-center gap-2">
        <button
          onClick={() => go({ nextDate: addDays(from, view === 'week' ? -7 : -1) })}
          aria-label={view === 'week' ? 'Previous week' : 'Previous day'}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 hover:bg-slate-50"
        >
          ←
        </button>
        <h2 className="min-w-0 flex-1 text-center text-lg font-medium">
          {view === 'week' ? `${formatShort(from)} – ${formatShort(to)}` : formatDayLong(date)}
          {view === 'day' && isToday && <span className="ml-2 rounded-full bg-indigo-100 px-2 py-0.5 align-middle text-xs text-indigo-700">Today</span>}
        </h2>
        <button
          onClick={() => go({ nextDate: addDays(from, view === 'week' ? 7 : 1) })}
          aria-label={view === 'week' ? 'Next week' : 'Next day'}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 hover:bg-slate-50"
        >
          →
        </button>
        {(view === 'week' ? weekStart(today) !== from : !isToday) && (
          <button onClick={() => go({ nextDate: today })} className="rounded-lg px-3 py-1.5 text-sm text-indigo-600 hover:bg-indigo-50">
            {view === 'week' ? 'This week' : 'Today'}
          </button>
        )}
      </div>

      <div className="mt-4 space-y-4">
        <ErrorBox message={actionError} />
        {notice && <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{notice}</p>}

        {view === 'day' && <AddTaskForm date={date} onAdd={addTask} />}

        {/* Unfinished tasks from earlier days */}
        {showOverdue && overdue.error && <ErrorState message={overdue.error} onRetry={overdue.reload} />}
        {showOverdue && overdueList.length > 0 && (
          <section className="rounded-2xl border border-amber-200 bg-amber-50/50 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-medium text-amber-900">Overdue ({overdueList.length})</h2>
              <button
                onClick={() => moveUnfinished(addDays(today, -1), today, 'today')}
                disabled={moving}
                className="rounded-lg bg-amber-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-amber-700 disabled:opacity-60"
              >
                Move all to today
              </button>
            </div>
            <ul className="mt-2 divide-y divide-amber-100">
              {overdueList.map((task) => (
                <TaskItem
                  key={task.id}
                  task={task}
                  showDate
                  onToggle={() => toggleOverdueTask(task)}
                  onUpdate={(changes) => updateOverdueTask(task, changes)}
                  onDelete={() => removeOverdueTask(task)}
                />
              ))}
            </ul>
          </section>
        )}

        {/* The tasks of the day / week */}
        {tasks.loading && <LoadingState text="Loading tasks…" />}
        {!tasks.loading && tasks.error && <ErrorState message={tasks.error} onRetry={tasks.reload} />}

        {!tasks.loading && !tasks.error && view === 'week' && (
          <WeekView
            days={Array.from({ length: 7 }, (_, i) => addDays(from, i))}
            tasks={list}
            today={today}
            onOpenDay={(day) => go({ nextView: 'day', nextDate: day })}
            onToggle={toggleTask}
          />
        )}

        {!tasks.loading && !tasks.error && view === 'day' && (
          <>
            {list.length === 0 ? (
              <EmptyState title="No tasks for this day" hint="Add one above to start planning." />
            ) : (
              <div className="rounded-2xl border border-slate-200 bg-white p-4">
                <ProgressBar progress={taskProgress(list)} noun="tasks" />
                <ul className="mt-2 divide-y divide-slate-100">
                  {list.map((task) => (
                    <TaskItem
                      key={task.id}
                      task={task}
                      onToggle={() => toggleTask(task)}
                      onUpdate={(changes) => updateTask(task, changes)}
                      onDelete={() => removeTask(task)}
                    />
                  ))}
                </ul>
              </div>
            )}

            {/* Only for today and past days: for a future day this would also pull in today's tasks. */}
            {date <= today && unfinishedCount > 0 && (
              <div>
                <button
                  onClick={() => moveUnfinished(date, nextDay, isToday ? 'tomorrow' : formatShort(nextDay))}
                  disabled={moving}
                  className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-60"
                >
                  {moving ? 'Moving…' : `Move unfinished to ${isToday ? 'tomorrow' : formatShort(nextDay)} →`}
                </button>
                {isToday && overdueList.length > 0 && (
                  <p className="mt-1 text-xs text-slate-500">This also moves your {overdueList.length} overdue {overdueList.length === 1 ? 'task' : 'tasks'}.</p>
                )}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
