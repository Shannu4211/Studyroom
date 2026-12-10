import { useState } from 'react'
import { errorMessage } from '../api/client'
import { catalogApi } from '../api/catalog'
import { ErrorBox } from './AuthLayout'

const LEVELS = [
  { value: 'beginner', label: 'Beginner', hint: 'Just starting: build the basics first.' },
  { value: 'intermediate', label: 'Intermediate', hint: 'Basics done: the standard books for the exam.' },
  { value: 'experienced', label: 'Experienced', hint: 'Second attempt or aiming high: depth, speed and past papers.' },
]

const LEVEL_KEY = 'studyroom.bookLevel' // the chosen level is remembered in this browser

function savedLevel() {
  const value = localStorage.getItem(LEVEL_KEY)
  return LEVELS.some((l) => l.value === value) ? value : 'beginner'
}

// Recommended books for one exam, by level.
// Props:
//   catalogId  – the library exam's id, e.g. "ssc-cgl"
//   books      – [{ title, author, level, subject?, why, url?, saved }] from the exam library
//   subjectIds – optional { subject name: your subject id }: a saved book is linked to that subject
export default function BooksPanel({ catalogId, books, subjectIds }) {
  // useState with a function: the function runs only once, on the first render.
  const [level, setLevel] = useState(savedLevel)
  // { book title: true } for books already in Resources. Starts from what the server says,
  // so books saved on an earlier visit show "✓ In Resources" too.
  const [saved, setSaved] = useState(() => Object.fromEntries(books.filter((b) => b.saved).map((b) => [b.title, true])))
  const [saving, setSaving] = useState('') // title of the book being saved (its button is disabled meanwhile)
  const [error, setError] = useState('')
  const [freeOnly, setFreeOnly] = useState(false) // show only books with a free official link

  function chooseLevel(value) {
    setLevel(value)
    localStorage.setItem(LEVEL_KEY, value)
  }

  // Save a book to the user's Resources page. The server keeps one copy per book, so this never duplicates.
  async function save(book) {
    setError('')
    setSaving(book.title)
    try {
      await catalogApi.saveBook(catalogId, book.title, (book.subject && subjectIds?.[book.subject]) || null)
      // Copy the old object and add one key: React only re-renders when it gets a NEW object.
      setSaved((prev) => ({ ...prev, [book.title]: true }))
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setSaving('')
    }
  }

  if (!books?.length) return null
  // With "Free only", show free books of every level (there are only a few per exam).
  const shown = freeOnly ? books.filter((b) => b.url) : books.filter((b) => b.level === level)
  const freeCount = books.filter((b) => b.url).length
  const levelLabel = (value) => LEVELS.find((l) => l.value === value).label

  return (
    <div>
      <div className="flex flex-wrap gap-2" role="tablist">
        {LEVELS.map((l) => (
          <button
            key={l.value}
            role="tab"
            aria-selected={!freeOnly && level === l.value}
            onClick={() => {
              chooseLevel(l.value)
              setFreeOnly(false)
            }}
            className={`rounded-full px-3 py-1 text-sm ring-1 ${
              !freeOnly && level === l.value ? 'bg-indigo-600 text-white ring-indigo-600' : 'text-slate-600 ring-slate-300 hover:bg-slate-50'
            }`}
          >
            {l.label}
          </button>
        ))}
        {freeCount > 0 && (
          <button
            role="tab"
            aria-selected={freeOnly}
            onClick={() => setFreeOnly(true)}
            className={`rounded-full px-3 py-1 text-sm ring-1 ${
              freeOnly ? 'bg-emerald-600 text-white ring-emerald-600' : 'text-emerald-700 ring-emerald-300 hover:bg-emerald-50'
            }`}
          >
            🆓 Free to read ({freeCount})
          </button>
        )}
      </div>
      <p className="mt-2 text-sm text-slate-500">
        {freeOnly
          ? 'Free and legal: official government websites (NCERT, NIOS, RBI, UPSC and others).'
          : LEVELS.find((l) => l.value === level).hint}
      </p>

      <div className="mt-3">
        <ErrorBox message={error} />
      </div>
      <ul className="space-y-2">
        {shown.map((book) => (
          <li key={book.title} className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="font-medium text-slate-800">
                  📘 {book.title}
                  {book.url && (
                    <span className="ml-2 rounded-full bg-emerald-50 px-2 py-0.5 align-middle text-xs font-normal text-emerald-700">
                      Free
                    </span>
                  )}
                </p>
                <p className="text-sm text-slate-500">{book.author}</p>
              </div>
              {saved[book.title] ? (
                <span className="shrink-0 text-xs font-medium text-emerald-700">✓ In Resources</span>
              ) : (
                <button
                  onClick={() => save(book)}
                  disabled={saving === book.title}
                  title="Add this book to your Resources page"
                  className="shrink-0 rounded-lg px-2 py-1 text-xs text-indigo-700 ring-1 ring-indigo-200 hover:bg-indigo-50 disabled:opacity-50"
                >
                  {saving === book.title ? 'Saving…' : '+ Save'}
                </button>
              )}
            </div>
            <p className="mt-2 text-sm text-slate-700">{book.why}</p>
            <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="text-slate-400">
                {book.subject ? `For: ${book.subject}` : 'For: the whole exam'}
                {freeOnly && ` · ${levelLabel(book.level)}`}
              </span>
              {book.url && (
                // rel="noreferrer": the other site can't see or control this page
                <a href={book.url} target="_blank" rel="noreferrer" className="font-medium text-emerald-700 hover:underline">
                  Read free ↗
                </a>
              )}
            </div>
          </li>
        ))}
      </ul>
      <p className="mt-3 text-xs text-slate-400">
        Popular, widely recommended books. Free links go only to official websites; other books are paid (we never link to
        pirated copies). Buy the latest edition, and finish one book before starting the next.
      </p>
    </div>
  )
}
