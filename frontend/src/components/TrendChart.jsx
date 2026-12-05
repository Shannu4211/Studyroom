import { formatShort } from '../utils/dates'

// A simple line chart drawn with SVG (no chart library, so nothing extra to download).
// Props: points = [{ id, name, date, score_percent, accuracy_percent }] (oldest first)
const W = 600
const H = 220
const PAD = { top: 12, right: 12, bottom: 28, left: 36 }

export default function TrendChart({ points }) {
  if (points.length === 0) return null

  // The y axis always shows 0–100%. If a score is negative, it goes below 0.
  const values = points.flatMap((p) => [p.score_percent, p.accuracy_percent]).filter((v) => v !== null)
  const minY = Math.min(0, Math.floor(Math.min(...values) / 25) * 25)
  const maxY = 100
  const innerW = W - PAD.left - PAD.right
  const innerH = H - PAD.top - PAD.bottom

  // Position of point i, and of a value on the y axis.
  const x = (i) => PAD.left + (points.length === 1 ? innerW / 2 : (i * innerW) / (points.length - 1))
  const y = (v) => PAD.top + ((maxY - v) * innerH) / (maxY - minY)

  const gridValues = []
  for (let v = minY; v <= maxY; v += 25) gridValues.push(v)

  // One line per series. Tests with no accuracy (nothing attempted) leave a gap.
  const series = [
    { key: 'score_percent', label: 'Score %', color: 'var(--color-indigo-500)' },
    { key: 'accuracy_percent', label: 'Accuracy %', color: 'var(--color-emerald-500)' },
  ]
  const pathFor = (key) =>
    points
      .map((p, i) => (p[key] === null ? null : `${x(i)},${y(p[key])}`))
      .reduce((parts, pt) => {
        if (pt === null) parts.push([])
        else parts[parts.length - 1].push(pt)
        return parts
      }, [[]])
      .filter((part) => part.length > 0)

  const summary = points.map((p) => `${p.name}: score ${p.score_percent}%`).join(', ')

  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-label={`Score trend: ${summary}`}>
        {gridValues.map((v) => (
          <g key={v}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(v)} y2={y(v)} style={{ stroke: v === 0 ? 'var(--color-slate-300)' : 'var(--color-slate-100)' }} />
            <text x={PAD.left - 6} y={y(v) + 4} textAnchor="end" fontSize="11" style={{ fill: 'var(--color-slate-400)' }}>
              {v}
            </text>
          </g>
        ))}

        {series.map((s) =>
          pathFor(s.key).map((part, idx) => (
            <polyline key={`${s.key}-${idx}`} points={part.join(' ')} fill="none" style={{ stroke: s.color }} strokeWidth="2.5" strokeLinejoin="round" />
          )),
        )}

        {points.map((p, i) => (
          <g key={p.id}>
            {series.map((s) =>
              p[s.key] === null ? null : (
                <circle key={s.key} cx={x(i)} cy={y(p[s.key])} r="4" style={{ fill: 'var(--color-slate-50)', stroke: s.color }} strokeWidth="2">
                  {/* <title> shows a tooltip when you hover (or long-press) a dot */}
                  <title>{`${p.name} (${formatShort(p.date)}): ${s.label.replace(' %', '')} ${p[s.key]}%`}</title>
                </circle>
              ),
            )}
          </g>
        ))}

        {/* Dates under the first and last test */}
        <text x={x(0)} y={H - 8} textAnchor={points.length === 1 ? 'middle' : 'start'} fontSize="11" style={{ fill: 'var(--color-slate-500)' }}>
          {formatShort(points[0].date)}
        </text>
        {points.length > 1 && (
          <text x={x(points.length - 1)} y={H - 8} textAnchor="end" fontSize="11" style={{ fill: 'var(--color-slate-500)' }}>
            {formatShort(points[points.length - 1].date)}
          </text>
        )}
      </svg>

      <div className="mt-2 flex gap-4 text-xs text-slate-600">
        {series.map((s) => (
          <span key={s.key} className="flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: s.color }} />
            {s.label}
          </span>
        ))}
      </div>
    </div>
  )
}
