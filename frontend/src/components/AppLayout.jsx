import { useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import ErrorBoundary from './ErrorBoundary'
import InstallAppButton from './InstallAppButton'
import ThemeToggle from './ThemeToggle'
import { useTimer } from '../context/TimerContext'
import { navItems } from '../nav'

// The frame around every logged-in page: sidebar on desktop, hamburger menu on phones.
// <Outlet /> is where React Router puts the current page (Dashboard, Syllabus, ...).
export default function AppLayout() {
  const { user, logout } = useAuth()
  const { pathname } = useLocation() // the current address, e.g. "/notes"
  // State: is the mobile menu open?
  const [menuOpen, setMenuOpen] = useState(false)

  const closeMenu = () => setMenuOpen(false)

  return (
    <div className="min-h-screen md:flex">
      {/* Top bar: phones only */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 md:hidden">
        <Brand />
        <div className="flex items-center gap-2">
          <TimerChip />
          <button
            onClick={() => setMenuOpen(true)}
            aria-label="Open menu"
            className="rounded-lg px-3 py-1.5 text-xl text-slate-600 hover:bg-slate-100"
          >
            ☰
          </button>
        </div>
      </header>

      {/* Dark background behind the open mobile menu */}
      {menuOpen && <div className="fixed inset-0 z-40 bg-slate-900/30 md:hidden" onClick={closeMenu} />}

      {/* Sidebar: slides in on phones, always visible on desktop */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform md:sticky md:top-0 md:h-screen md:translate-x-0 ${
          menuOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between px-4 py-4">
          <Brand />
          <button
            onClick={closeMenu}
            aria-label="Close menu"
            className="rounded-lg px-2 py-1 text-slate-500 hover:bg-slate-100 md:hidden"
          >
            ✕
          </button>
        </div>

        <div className="hidden px-3 pb-3 md:block empty:hidden">
          <TimerChip />
        </div>

        <SearchBox onDone={closeMenu} />

        <nav className="flex-1 overflow-y-auto px-3 pb-3">
          {navItems.map((item) => (
            // NavLink knows if it matches the current URL, so we can highlight it.
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={closeMenu}
              className={({ isActive }) =>
                `mb-1 flex items-center gap-3 rounded-lg px-3 py-2 text-sm ${
                  isActive ? 'bg-indigo-50 font-medium text-indigo-700' : 'text-slate-600 hover:bg-slate-100'
                }`
              }
            >
              <span aria-hidden="true">{item.icon}</span>
              <span className="flex-1">{item.label}</span>
              {!item.ready && <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-400">Soon</span>}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-200 px-4 py-3">
          <NavLink to="/profile" onClick={closeMenu} className="-mx-2 block rounded-lg px-2 py-1 hover:bg-slate-100" title="Your profile">
            <p className="truncate text-sm font-medium">{user.name}</p>
            <p className="truncate text-xs text-slate-500">{user.email}</p>
          </NavLink>
          <div className="mt-2 flex gap-1">
            <NavLink to="/profile" onClick={closeMenu} className="rounded-lg px-2 py-1 text-sm text-slate-600 hover:bg-slate-100">
              Profile
            </NavLink>
            <button onClick={logout} className="rounded-lg px-2 py-1 text-sm text-slate-600 hover:bg-slate-100">
              Log out
            </button>
          </div>
          <InstallAppButton className="mt-1 -ml-2" />
          <div className="mt-2">
            <ThemeToggle />
          </div>
        </div>
      </aside>

      <main className="min-w-0 flex-1">
        <div className="mx-auto max-w-4xl px-4 py-6 md:py-8">
          {/* A crash on one page shows a message there; the sidebar keeps working.
              key={pathname}: moving to another page clears the error. */}
          <ErrorBoundary key={pathname}>
            <Outlet />
          </ErrorBoundary>
        </div>
      </main>
    </div>
  )
}

// Shows the running timer (e.g. "⏱ 24:13 Focus") on every page. Click it to open the Timer page.
// It shows nothing when the timer is not running.
function TimerChip() {
  const { timer, clockText } = useTimer()
  if (timer.phase === 'idle') return null
  const isFocus = timer.phase === 'focus'
  return (
    <NavLink
      to="/timer"
      className={`flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium ${
        isFocus ? 'bg-indigo-50 text-indigo-700' : 'bg-emerald-50 text-emerald-700'
      }`}
    >
      <span aria-hidden="true">⏱</span>
      <span className="tabular-nums">{clockText}</span>
      <span className="text-xs font-normal">
        {isFocus ? 'Focus' : 'Break'}
        {timer.running ? '' : ' · paused'}
      </span>
    </NavLink>
  )
}

function Brand() {
  return (
    <div className="flex items-center gap-2 font-semibold">
      <span className="grid h-8 w-8 place-items-center rounded-lg bg-indigo-600 text-white">S</span>
      Study Room
    </div>
  )
}

// The search box at the top of the menu: opens /search?q=...
function SearchBox({ onDone }) {
  const navigate = useNavigate()
  const [text, setText] = useState('')
  function submit(e) {
    e.preventDefault()
    if (text.trim().length < 2) return
    navigate(`/search?q=${encodeURIComponent(text.trim())}`)
    onDone()
  }
  return (
    <form onSubmit={submit} className="px-3 pb-3" role="search">
      <input
        type="search"
        value={text}
        onChange={(e) => setText(e.target.value)}
        maxLength={100}
        placeholder="🔍 Search everything…"
        aria-label="Search everything"
        className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-sm outline-none focus:border-indigo-500"
      />
    </form>
  )
}
