import { dayOfMonth, weekdayShort } from '../utils/dates'
import { taskProgress } from '../utils/tasks'

const DOT = { high: 'bg-red-400', medium: 'bg-amber-400', low: 'bg-slate-300' }

// Seven day cards, Monday to Sunday.
// Props:
//   days       - the 7 dates ("YYYY-MM-DD")
//   tasks      - all tasks of the week
//   today      - today's date (to highlight it)
//   onOpenDay(date) - open that day in the Day view
//   onToggle(task)  - checkbox clicked
export default function WeekView({ days, tasks, today, onOpenDay, onToggle }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {days.map((day) => {
        const dayTasks = tasks.filter((t) => t.date === day)
        const { done, total } = taskProgress(dayTasks)
        const isToday = day === today
        return (
          <section
            key={day}
            className={`rounded-2xl border bg-white p-4 ${isToday ? 'border-indigo-300 ring-1 ring-indigo-200' : 'border-slate-200'}`}
          >
            <button onClick={() => onOpenDay(day)} className="flex w-full items-center justify-between text-left" title="Open this day">
              <span className="font-medium">
                {weekdayShort(day)} {dayOfMonth(day)}
                {isToday && <span className="ml-2 rounded-full bg-indigo-100 px-2 py-0.5 text-xs text-indigo-700">Today</span>}
              </span>
              <span className="text-xs text-slate-500">{total === 0 ? 'No tasks' : `${done}/${total} done`}</span>
            </button>

            {total > 0 ? (
              <ul className="mt-2 space-y-1.5">
                {dayTasks.map((task) => (
                  <li key={task.id} className="flex items-start gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={task.done}
                      onChange={() => onToggle(task)}
                      aria-label={`Mark "${task.title}" as ${task.done ? 'not done' : 'done'}`}
                      className="mt-0.5 h-4 w-4 shrink-0 cursor-pointer accent-indigo-600"
                    />
                    <span className={`h-2 w-2 shrink-0 translate-y-1.5 rounded-full ${DOT[task.priority]}`} title={`${task.priority} priority`} />
                    <span className={`min-w-0 wrap-break-word ${task.done ? 'text-slate-400 line-through' : ''}`}>{task.title}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <button onClick={() => onOpenDay(day)} className="mt-2 text-sm text-indigo-600 hover:underline">
                + Plan this day
              </button>
            )}
          </section>
        )
      })}
    </div>
  )
}
