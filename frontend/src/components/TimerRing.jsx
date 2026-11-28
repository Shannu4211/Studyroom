const RADIUS = 90
const CIRCUMFERENCE = 2 * Math.PI * RADIUS

// The big round countdown.
// Props: fraction (0 to 1: how much has passed), clockText ("24:13"), label (small text above the time), tone ('focus' | 'break' | 'idle')
export default function TimerRing({ fraction, clockText, label, tone }) {
  const color = { focus: '#4f46e5', break: '#10b981', idle: '#94a3b8' }[tone]
  return (
    <div className="relative mx-auto h-60 w-60 sm:h-64 sm:w-64" role="timer" aria-label={`${label}: ${clockText}`}>
      <svg viewBox="0 0 200 200" className="h-full w-full -rotate-90" aria-hidden="true">
        <circle cx="100" cy="100" r={RADIUS} fill="none" stroke="#e2e8f0" strokeWidth="10" />
        <circle
          cx="100"
          cy="100"
          r={RADIUS}
          fill="none"
          stroke={color}
          strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray={CIRCUMFERENCE}
          strokeDashoffset={CIRCUMFERENCE * (1 - fraction)}
        />
      </svg>
      <div className="absolute inset-0 grid place-content-center text-center">
        <p className="text-sm text-slate-500">{label}</p>
        <p className="text-5xl font-semibold tabular-nums">{clockText}</p>
      </div>
    </div>
  )
}
