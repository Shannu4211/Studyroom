// Fixed lists used by the Resources and Current Affairs pages.
// The values must match the server (backend/app/schemas/resources.py and current_affairs.py).

export const RESOURCE_TYPES = [
  { value: 'website', label: 'Website', icon: '🌐' },
  { value: 'video', label: 'Video', icon: '▶️' },
  { value: 'pdf', label: 'PDF', icon: '📄' },
  { value: 'book', label: 'Book', icon: '📕' },
  { value: 'other', label: 'Other', icon: '🔗' },
]

export const typeInfo = (value) => RESOURCE_TYPES.find((t) => t.value === value) ?? RESOURCE_TYPES[RESOURCE_TYPES.length - 1]

export const CA_CATEGORIES = [
  { value: 'polity', label: 'Polity & Governance', style: 'bg-indigo-50 text-indigo-700' },
  { value: 'economy', label: 'Economy', style: 'bg-emerald-50 text-emerald-700' },
  { value: 'ir', label: 'International Relations', style: 'bg-sky-50 text-sky-700' },
  { value: 'environment', label: 'Environment & Ecology', style: 'bg-green-50 text-green-700' },
  { value: 'sci_tech', label: 'Science & Tech', style: 'bg-violet-50 text-violet-700' },
  { value: 'history_culture', label: 'History & Culture', style: 'bg-amber-50 text-amber-800' },
  { value: 'geography', label: 'Geography', style: 'bg-teal-50 text-teal-700' },
  { value: 'social', label: 'Social Issues', style: 'bg-rose-50 text-rose-700' },
  { value: 'security', label: 'Security & Defence', style: 'bg-slate-200 text-slate-700' },
  { value: 'schemes', label: 'Schemes & Policies', style: 'bg-orange-50 text-orange-700' },
  { value: 'reports', label: 'Reports & Indices', style: 'bg-cyan-50 text-cyan-700' },
  { value: 'awards_sports', label: 'Awards & Sports', style: 'bg-yellow-50 text-yellow-800' },
  { value: 'other', label: 'Other', style: 'bg-slate-100 text-slate-600' },
]

export const categoryInfo = (value) => CA_CATEGORIES.find((c) => c.value === value) ?? CA_CATEGORIES[CA_CATEGORIES.length - 1]
