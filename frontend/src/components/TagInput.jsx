import { useState } from 'react'

// Type a tag and press Enter (or comma) to add it. Click ✕ to remove one.
// Props: tags (the current list), onChange(newList).
export default function TagInput({ tags, onChange, max = 10 }) {
  const [text, setText] = useState('') // what the user is typing right now

  function addTag(raw) {
    const tag = raw.trim().toLowerCase().slice(0, 30)
    if (!tag || tags.includes(tag) || tags.length >= max) return
    onChange([...tags, tag])
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault() // don't submit a form or type the comma
      addTag(text)
      setText('')
    } else if (e.key === 'Backspace' && !text && tags.length > 0) {
      onChange(tags.slice(0, -1)) // backspace on an empty box removes the last tag
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2 py-1.5 focus-within:border-indigo-500 focus-within:ring-2 focus-within:ring-indigo-100">
      {tags.map((tag) => (
        <span key={tag} className="flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs text-indigo-700">
          #{tag}
          <button
            type="button"
            onClick={() => onChange(tags.filter((t) => t !== tag))}
            aria-label={`Remove tag ${tag}`}
            className="text-indigo-400 hover:text-indigo-700"
          >
            ✕
          </button>
        </span>
      ))}
      {tags.length < max && (
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          onBlur={() => {
            addTag(text)
            setText('')
          }}
          maxLength={30}
          placeholder={tags.length === 0 ? 'Add tags (press Enter)' : 'Add tag'}
          className="min-w-24 flex-1 bg-transparent px-1 py-0.5 text-sm outline-none"
        />
      )}
    </div>
  )
}
