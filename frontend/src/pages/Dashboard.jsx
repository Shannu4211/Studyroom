import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import { errorMessage } from '../api/client'
import { dashboardApi } from '../api/dashboard'
import { tasksApi } from '../api/tasks'
import { ErrorBox } from '../components/AuthLayout'
import { DayBars } from '../components/Charts'
import ProgressBar from '../components/ProgressBar'
import { ReadinessBadge } from '../components/Readiness'
import { ErrorState, LoadingState } from '../components/StateViews'
import { useAuth } from '../context/AuthContext'
import { useFetch } from '../hooks/useFetch'
import { formatDay, todayISO } from '../utils/dates'
import { dueLabel, stageLabel } from '../utils/revision'
import { sortTasks, taskProgress } from '../utils/tasks'
import { formatDuration, goalProgress } from '../utils/timer'

const SHOW_TASKS = 6 // how many of today's tasks the card lists
const SHOW_EXAMS = 5

// The home page. One request (/api/dashboard) fills all the cards.
export default function Dashboard() {
  const { user } = useAuth()

  // useState with a function = "work this out once, on the first render".
  // We send today's date ourselves, because the server runs on UTC.
  const [today] = useState(todayISO)
  const fetcher = useCallback(() => dashboardApi.get(today), [today])
  const { data, setData, loading, error, reload } = useFetch(fetcher)

  const [actionError, setActionError] = useState('')

  // Tick a task off right on the dashboard.
  async function toggleTask(task) {
    setActionError('')
    try {
      const updated = await tasksApi.update(task.id, { done: !task.done })
      setData((d) => {
        const items = sortTasks(d.tasks.items.map((t) => (t.id === updated.id ? updated : t)))
        return { ...d, tasks: { ...d.tasks, items, done: items.filter((t) => t.done).length } }
      })
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  return (
    <div>
      <h1 className="text-2xl font-semibold">Hello, {user.name} 👋</h1>
      <p className="mt-1 text-slate-500">
        {user.target_exam ? `Preparing for ${user.target_exam}` : 'Set your target exam to stay focused'} · {formatDay(today)}
      </p>

      <div className="mt-6">
        <ErrorBox message={actionError} />
        {loading && <LoadingState text="Loading your dashboard…" />}
        {!loading && error && <ErrorState message={error} onRetry={reload} />}

        {!loading && !error && data && (
          <div className="grid gap-4 md:grid-cols-2">
            <NextStepsCard steps={data.next_steps ?? []} />
            <CountdownCard exams={data.exams} />
            <StudyCard study={data.study} />
            <TasksCard tasks={data.tasks} overdueCount={data.overdue_count} onToggle={toggleTask} />
            <SyllabusCard exams={data.exams} />
            <RevisionCard revision={data.revision} />
          </div>
        )}
      </div>
    </div>
  )
}

function Card({ title, link, linkText, children }) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5">
      <div className="flex items-baseline justify-between gap-2">
        <h2 className="font-medium">{title}</h2>
        {link && (
          <Link to={link} className="text-sm text-indigo-600 hover:underline">
            {linkText}
          </Link>
        )}
      </div>
      <div className="mt-3">{children}</div>
    </section>
  )
}

// How each kind of suggestion looks, and where clicking it takes you.
const STEP_KINDS = {
  revise: { icon: '🔁', style: 'bg-amber-50 text-amber-800', link: () => '/revision' },
  weak: { icon: '📉', style: 'bg-rose-50 text-rose-800', link: (s) => `/syllabus/${s.exam_id}` },
  stalled: { icon: '⏸', style: 'bg-slate-100 text-slate-700', link: (s) => `/syllabus/${s.exam_id}` },
  high: { icon: '🔴', style: 'bg-indigo-50 text-indigo-800', link: (s) => `/syllabus/${s.exam_id}` },
}

// "What to study next" (update #20): up to 5 topics picked by the server, each with its reason.
// It takes the whole width on bigger screens (md:col-span-2) because it's the first thing to look at.
function NextStepsCard({ steps }) {
  return (
    <div className="md:col-span-2">
      <Card title="🧭 What to study next">
        {steps.length === 0 ? (
          <p className="text-sm text-slate-500">
            Nothing to suggest yet. Add an exam (the Exam library is the quickest), mark topics as done, and log your mock
            tests with marks per subject: suggestions appear here.
          </p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {steps.map((step) => {
              const kind = STEP_KINDS[step.kind]
              return (
                <li key={step.topic_id}>
                  <Link to={kind.link(step)} className="-mx-2 flex items-start gap-3 rounded-lg px-2 py-2 hover:bg-slate-50">
                    <span className={`mt-0.5 shrink-0 rounded-full px-2 py-0.5 text-xs ${kind.style}`} aria-hidden="true">
                      {kind.icon}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block wrap-break-word text-sm font-medium">{step.topic_name}</span>
                      <span className="block text-xs text-slate-500">
                        {step.reason} · {step.subject_name}, {step.exam_name}
                      </span>
                    </span>
                    <span className="shrink-0 text-sm text-indigo-600" aria-hidden="true">
                      →
                    </span>
                  </Link>
                </li>
              )
            })}
          </ul>
        )}
      </Card>
    </div>
  )
}

// "Days left" for the nearest upcoming exam
function CountdownCard({ exams }) {
  const upcoming = exams.filter((e) => e.days_left !== null && e.days_left >= 0) // the API sends the nearest first
  const [next, ...others] = upcoming

  return (
    <Card title="Exam countdown" link="/syllabus" linkText="Syllabus →">
      {!next ? (
        <p className="text-sm text-slate-500">
          {exams.length === 0
            ? 'Add an exam in the Syllabus page to see the countdown.'
            : 'Set a date on one of your exams to see the countdown.'}
        </p>
      ) : (
        <div>
          <p className="text-4xl font-semibold text-indigo-600">
            {next.days_left === 0 ? 'Today!' : next.days_left}
            {next.days_left > 0 && <span className="ml-2 text-base font-normal text-slate-500">{next.days_left === 1 ? 'day left' : 'days left'}</span>}
          </p>
          <p className="mt-1 font-medium">{next.name}</p>
          <p className="text-sm text-slate-500">{formatDay(next.exam_date)}</p>
          {others.length > 0 && (
            <ul className="mt-3 space-y-1 border-t border-slate-100 pt-3 text-sm text-slate-600">
              {others.slice(0, 3).map((e) => (
                <li key={e.id} className="flex justify-between gap-2">
                  <span className="truncate">{e.name}</span>
                  <span className="shrink-0 text-slate-500">{e.days_left === 0 ? 'Today' : `${e.days_left} d`}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </Card>
  )
}

// Study time from the focus timer: today, the streak, this week and the last 7 days.
// Props: study = { today_minutes, week_minutes, streak: { current, longest }, daily: [{ date, minutes }] }
function StudyCard({ study }) {
  const { today_minutes, week_minutes, streak, daily, goal_minutes } = study
  const goal = goalProgress(today_minutes, goal_minutes) // null when there is no daily goal
  const days = (n) => `${n} ${n === 1 ? 'day' : 'days'}`
  let streakText = goal ? 'Reach your goal today to start a streak' : 'Study today to start a streak'
  if (streak.current > 0) streakText = `🔥 ${days(streak.current)} in a row`
  else if (streak.longest > 0) streakText = `Best streak so far: ${days(streak.longest)}`

  return (
    <Card title="Study time" link="/timer?tab=stats" linkText="All stats →">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
        <div>
          <p className="text-4xl font-semibold text-indigo-600">{formatDuration(today_minutes)}</p>
          <p className="text-sm text-slate-500">today</p>
        </div>
        <div className="text-right text-sm text-slate-600">
          <p className="font-medium">{streakText}</p>
          <p>This week: {formatDuration(week_minutes)}</p>
        </div>
      </div>

      {goal ? (
        <div className="mt-3">
          <div className="h-2 overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-valuenow={goal.percent} aria-valuemin={0} aria-valuemax={100} aria-label="Daily goal">
            <div className={`h-full rounded-full ${goal.done ? 'bg-emerald-500' : 'bg-indigo-500'}`} style={{ width: `${goal.percent}%` }} />
          </div>
          <p className="mt-1 text-xs text-slate-500">
            {goal.done ? `🎉 Goal reached: ${formatDuration(goal_minutes)} a day` : `${goal.percent}% of your ${formatDuration(goal_minutes)} goal`}
          </p>
        </div>
      ) : (
        <p className="mt-2 text-xs text-slate-500">
          <Link to="/profile" className="text-indigo-600 hover:underline">
            Set a daily goal →
          </Link>
        </p>
      )}

      {today_minutes === 0 && (
        <p className="mt-3 text-sm text-slate-500">
          No study yet today.{' '}
          <Link to="/timer" className="font-medium text-indigo-600 hover:underline">
            Start a focus session →
          </Link>
        </p>
      )}

      <div className="mt-4">
        <DayBars days={daily} compact />
      </div>
    </Card>
  )
}

function TasksCard({ tasks, overdueCount, onToggle }) {
  const shown = tasks.items.slice(0, SHOW_TASKS)
  return (
    <Card title="Today's tasks" link="/planner" linkText="Planner →">
      {overdueCount > 0 && (
        <Link to="/planner" className="mb-3 block rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800 hover:bg-amber-100">
          ⚠ {overdueCount} unfinished {overdueCount === 1 ? 'task' : 'tasks'} from earlier days →
        </Link>
      )}
      {tasks.total === 0 ? (
        <p className="text-sm text-slate-500">
          Nothing planned for today. <Link to="/planner" className="text-indigo-600 hover:underline">Plan your day →</Link>
        </p>
      ) : (
        <>
          <ProgressBar progress={taskProgress(tasks.items)} noun="tasks" />
          <ul className="mt-2 space-y-1">
            {shown.map((task) => (
              <li key={task.id} className="flex items-start gap-3 py-1">
                <input
                  type="checkbox"
                  checked={task.done}
                  onChange={() => onToggle(task)}
                  aria-label={`Mark "${task.title}" as ${task.done ? 'not done' : 'done'}`}
                  className="mt-0.5 h-5 w-5 shrink-0 cursor-pointer accent-indigo-600"
                />
                <span className={`min-w-0 wrap-break-word text-sm ${task.done ? 'text-slate-400 line-through' : ''}`}>{task.title}</span>
              </li>
            ))}
          </ul>
          {tasks.items.length > shown.length && (
            <Link to="/planner" className="mt-1 inline-block text-sm text-indigo-600 hover:underline">
              + {tasks.items.length - shown.length} more
            </Link>
          )}
        </>
      )}
    </Card>
  )
}

function SyllabusCard({ exams }) {
  return (
    <Card title="Syllabus progress" link="/syllabus" linkText="Syllabus →">
      {exams.length === 0 ? (
        <p className="text-sm text-slate-500">
          No exams yet. <Link to="/syllabus" className="text-indigo-600 hover:underline">Add your first exam →</Link>
        </p>
      ) : (
        <ul className="space-y-4">
          {exams.slice(0, SHOW_EXAMS).map((exam) => (
            <li key={exam.id}>
              <div className="flex items-center justify-between gap-2">
                <Link to={`/syllabus/${exam.id}`} className="min-w-0 truncate text-sm font-medium hover:text-indigo-700">
                  {exam.name}
                </Link>
                <ReadinessBadge readiness={exam.readiness} />
              </div>
              <div className="mt-1.5">
                <ProgressBar progress={exam.progress} />
              </div>
            </li>
          ))}
          {exams.length > SHOW_EXAMS && (
            <li>
              <Link to="/syllabus" className="text-sm text-indigo-600 hover:underline">
                + {exams.length - SHOW_EXAMS} more
              </Link>
            </li>
          )}
        </ul>
      )}
    </Card>
  )
}

function RevisionCard({ revision }) {
  return (
    <Card title="Due for revision" link="/revision" linkText="Revision →">
      {revision.count === 0 ? (
        <p className="text-sm text-slate-500">
          Nothing due today. Topics you mark as done come back here after 1, 7, 30 and 90 days.
        </p>
      ) : (
        <>
          <p className="text-sm text-slate-500">
            {revision.count} {revision.count === 1 ? 'topic is' : 'topics are'} due
          </p>
          <ul className="mt-2 divide-y divide-slate-100">
            {revision.items.map((item) => (
              <li key={item.topic_id} className="flex items-start justify-between gap-3 py-2">
                <div className="min-w-0">
                  <p className="wrap-break-word text-sm font-medium">{item.topic_name}</p>
                  <p className="text-xs text-slate-500">
                    {[item.subject_name, stageLabel(item.revision_number, item.total_revisions)].filter(Boolean).join(' · ')}
                  </p>
                </div>
                <span className={`shrink-0 text-xs ${item.days < 0 ? 'font-medium text-amber-700' : 'text-slate-500'}`}>
                  {dueLabel(item.days)}
                </span>
              </li>
            ))}
          </ul>
          <Link to="/revision" className="mt-1 inline-block text-sm text-indigo-600 hover:underline">
            {revision.count > revision.items.length ? `+ ${revision.count - revision.items.length} more · ` : ''}Open the revision planner →
          </Link>
        </>
      )}
    </Card>
  )
}
