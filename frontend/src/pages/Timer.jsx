import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { statsApi } from '../api/study'
import ConfirmDialog from '../components/ConfirmDialog'
import StatsView from '../components/StatsView'
import TimerRing from '../components/TimerRing'
import TimerSettings from '../components/TimerSettings'
import TopicPicker from '../components/TopicPicker'
import { useTimer } from '../context/TimerContext'
import { useFetch } from '../hooks/useFetch'
import { todayISO } from '../utils/dates'
import { formatClock, formatDuration, progress } from '../utils/timer'

// Page: the focus timer and the study stats, on two tabs (?tab=stats for the second one).
export default function Timer() {
  const [params, setParams] = useSearchParams()
  const tab = params.get('tab') === 'stats' ? 'stats' : 'timer'

  return (
    <div>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Timer</h1>
          <p className="mt-1 text-sm text-slate-500">Focus in short rounds, and watch your study time grow.</p>
        </div>
        <div className="flex rounded-lg bg-slate-100 p-1 text-sm" role="group" aria-label="Tab">
          {[
            { value: 'timer', label: 'Timer' },
            { value: 'stats', label: 'Stats' },
          ].map((t) => (
            <button
              key={t.value}
              onClick={() => setParams(t.value === 'stats' ? { tab: 'stats' } : {})}
              aria-pressed={tab === t.value}
              className={`rounded-md px-4 py-1.5 ${tab === t.value ? 'bg-white font-medium shadow-sm' : 'text-slate-600'}`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-6">{tab === 'stats' ? <StatsView /> : <TimerTab />}</div>
    </div>
  )
}

function TimerTab() {
  const { timer, now, clockText, studied, settings, startFocus, pauseTimer, resumeTimer, stopTimer } = useTimer()
  const [topic, setTopic] = useState(null) // { id, name } chosen before starting, or null
  const [confirmStop, setConfirmStop] = useState(false)

  const idle = timer.phase === 'idle'
  const isFocus = timer.phase === 'focus'
  const tone = idle ? 'idle' : timer.phase
  const label = idle ? 'Ready to focus' : `${isFocus ? 'Focus' : 'Break'}${timer.running ? '' : ' · paused'}`

  return (
    <div className="space-y-4">
      <SaveNotice />

      <section className="rounded-2xl border border-slate-200 bg-white p-6 text-center">
        <TimerRing
          fraction={progress(timer, now)}
          clockText={idle ? formatClock(settings.focusMinutes * 60000) : clockText}
          label={label}
          tone={tone}
        />

        <p className="mt-4 min-h-6 text-sm text-slate-600">
          {!idle && isFocus && (timer.topicName ? `Studying: ${timer.topicName}` : 'No topic selected')}
          {!idle && !isFocus && 'Take a breather. Stretch, drink some water.'}
          {idle && `${settings.focusMinutes} min focus · ${settings.breakMinutes} min break`}
        </p>

        <div className="mt-4 flex flex-wrap items-center justify-center gap-3">
          {idle && (
            <button
              onClick={() => startFocus({ topicId: topic?.id, topicName: topic?.name })}
              className="rounded-xl bg-indigo-600 px-8 py-3 text-lg font-medium text-white hover:bg-indigo-700"
            >
              Start focus
            </button>
          )}
          {!idle && (
            <>
              <button
                onClick={timer.running ? pauseTimer : resumeTimer}
                className="rounded-xl bg-indigo-600 px-6 py-2.5 font-medium text-white hover:bg-indigo-700"
              >
                {timer.running ? 'Pause' : 'Resume'}
              </button>
              <button
                onClick={isFocus ? () => setConfirmStop(true) : stopTimer}
                className="rounded-xl border border-slate-300 bg-white px-6 py-2.5 font-medium text-slate-700 hover:bg-slate-50"
              >
                {isFocus ? 'Stop' : 'Skip break'}
              </button>
            </>
          )}
        </div>
      </section>

      {idle && (
        <section className="rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="font-medium">What will you study? <span className="text-sm font-normal text-slate-500">(optional)</span></h2>
          <p className="mb-3 mt-1 text-xs text-slate-500">Pick a topic to see your time per subject in Stats.</p>
          <TopicPicker value={topic?.id ?? ''} onChange={(id, t) => setTopic(id && t ? { id, name: t.name } : null)} />
        </section>
      )}

      <TodayLine />
      <TimerSettings />

      {confirmStop && (
        <ConfirmDialog
          title="Stop this session?"
          message={
            studied >= 1
              ? `You studied for ${formatDuration(studied)}. That time will be saved.`
              : 'You have studied for less than a minute, so nothing will be saved.'
          }
          confirmLabel="Stop"
          onConfirm={() => {
            setConfirmStop(false)
            stopTimer()
          }}
          onCancel={() => setConfirmStop(false)}
        />
      )}
    </div>
  )
}

// A short summary under the timer: today's time and the streak.
function TodayLine() {
  const { savedVersion } = useTimer()
  const [today] = useState(todayISO)
  const fetcher = useCallback(() => statsApi.get(today), [today])
  const { data } = useFetch(fetcher, savedVersion) // if this fails the timer still works, so we just show nothing

  if (!data) return null
  return (
    <p className="text-center text-sm text-slate-600">
      Today: <span className="font-medium">{formatDuration(data.today_minutes)}</span>
      {data.goal_minutes > 0 && <> of {formatDuration(data.goal_minutes)}{data.today_minutes >= data.goal_minutes ? ' 🎉' : ''}</>}
      {data.streak.current > 0 && (
        <>
          {' · '}🔥 {data.streak.current} {data.streak.current === 1 ? 'day' : 'days'} in a row
        </>
      )}
      {' · '}
      <Link to="/timer?tab=stats" className="text-indigo-600 hover:underline">
        See all stats →
      </Link>
    </p>
  )
}

// Messages about saving sessions: "saved", "waiting to be saved", or a problem.
function SaveNotice() {
  const { pendingCount, saveStatus, saveError, retrySave, lastSaved } = useTimer()
  const [showSaved, setShowSaved] = useState(false)

  // Show "Saved" for a few seconds after a session reaches the server.
  useEffect(() => {
    if (!lastSaved) return
    setShowSaved(true)
    const id = setTimeout(() => setShowSaved(false), 6000)
    return () => clearTimeout(id)
  }, [lastSaved])

  return (
    <>
      {pendingCount > 0 && (
        <div className="rounded-xl bg-amber-50 px-4 py-3 text-sm text-amber-900" role="status">
          {pendingCount} {pendingCount === 1 ? 'session is' : 'sessions are'} waiting to be saved.{' '}
          {saveStatus === 'saving'
            ? 'Saving…'
            : saveStatus === 'error'
              ? `${saveError} The server may be waking up. We will try again automatically.`
              : 'We will try again automatically.'}{' '}
          <button onClick={() => retrySave()} disabled={saveStatus === 'saving'} className="font-medium underline">
            Try now
          </button>
        </div>
      )}
      {pendingCount === 0 && saveError && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{saveError}</p>}
      {showSaved && pendingCount === 0 && lastSaved && (
        <p className="rounded-xl bg-emerald-50 px-4 py-3 text-sm text-emerald-800" role="status">
          ✓ Saved {formatDuration(lastSaved.minutes)} of focus time.
        </p>
      )}
    </>
  )
}
