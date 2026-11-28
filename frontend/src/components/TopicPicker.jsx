import { useCallback, useState } from 'react'
import { syllabusApi } from '../api/syllabus'
import { useFetch } from '../hooks/useFetch'
import { groupByExam } from '../utils/subjects'

// Pick a syllabus topic in two steps: first a subject, then one of its topics.
// Props: value (the chosen topic id, or ''), onChange(topicId, topic)
// `topic` is the whole topic ({ id, name, ... }), or null when nothing is chosen.
export default function TopicPicker({ value, onChange }) {
  // The subject is only used to decide which topics to show, so it lives here, not in the parent.
  const [subjectId, setSubjectId] = useState('')

  const subjects = useFetch(syllabusApi.listAllSubjects)
  const topicsFetcher = useCallback(
    () => (subjectId ? syllabusApi.listTopics(subjectId) : Promise.resolve([])),
    [subjectId],
  )
  const topics = useFetch(topicsFetcher)

  function changeSubject(id) {
    setSubjectId(id)
    onChange('', null) // the old topic belongs to the old subject
  }

  if (subjects.loading) return <p className="text-sm text-slate-500">Loading subjects…</p>
  if (subjects.error) return <p className="text-sm text-amber-700">Couldn&apos;t load your subjects. You can still add the task.</p>
  if (subjects.data.length === 0) {
    return <p className="text-sm text-slate-500">Add subjects and topics in the Syllabus page to link tasks to them.</p>
  }

  return (
    <div className="grid gap-2 sm:grid-cols-2">
      <select
        value={subjectId}
        onChange={(e) => changeSubject(e.target.value)}
        aria-label="Subject"
        className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500"
      >
        <option value="">Choose a subject…</option>
        {groupByExam(subjects.data).map(([examName, list]) => (
          <optgroup key={examName} label={examName}>
            {list.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value, (topics.data ?? []).find((t) => t.id === e.target.value) ?? null)}
        disabled={!subjectId || topics.loading}
        aria-label="Topic"
        className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500 disabled:bg-slate-50 disabled:text-slate-400"
      >
        <option value="">{topics.error ? "Couldn't load topics" : subjectId ? 'No topic' : 'Pick a subject first'}</option>
        {(topics.data ?? []).map((t) => (
          <option key={t.id} value={t.id}>
            {t.name}
          </option>
        ))}
      </select>
    </div>
  )
}
