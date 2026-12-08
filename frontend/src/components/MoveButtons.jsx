// Two small arrow buttons to move an item up or down in its list (works on phones, unlike dragging).
// Props: onMove(-1 | 1), isFirst, isLast, label (what is being moved, for screen readers)
export default function MoveButtons({ onMove, isFirst, isLast, label }) {
  const style = 'rounded px-1 text-xs text-slate-400 hover:bg-slate-100 hover:text-slate-700 disabled:opacity-30 disabled:hover:bg-transparent'
  return (
    <span className="inline-flex shrink-0 flex-col leading-none">
      <button type="button" onClick={() => onMove(-1)} disabled={isFirst} aria-label={`Move ${label} up`} title="Move up" className={style}>
        ▲
      </button>
      <button type="button" onClick={() => onMove(1)} disabled={isLast} aria-label={`Move ${label} down`} title="Move down" className={style}>
        ▼
      </button>
    </span>
  )
}
