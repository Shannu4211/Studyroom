import { useCallback } from 'react'
import { syllabusApi } from '../api/syllabus'
import { useFetch } from '../hooks/useFetch'
import { groupByExam } from '../utils/subjects'

// Link something to a subject and (optionally) one of its topics. Both values come from the parent,
// so this works for editing too (the saved subject is shown straight away).
// Props:
//   subjectId, topicId          - '' when nothing is chosen
//   onChange({ subjectId, topicId })
//   noSubjectLabel              - text of the empty choice in the subject list
export default function SubjectTopicPicker({ subjectId, topicId, onChange, noSubjectLabel = 'No subject' }) {
  const subjects = useFetch(syllabusApi.listAllSubjects)
  // useCallback: the topics are only loaded again when the chosen subject changes.
  const topicsFetcher = useCallback(
    () => (subjectId ? syllabusApi.listTopics(subjectId) : Promise.resolve([])),
    [subjectId],
  )
  const topics = useFetch(topicsFetcher)

  if (subjects.loading) return <p className="text-sm text-slate-500">Loading subjects…</p>
  if (subjects.error) return <p className="text-sm text-amber-700">Couldn&apos;t load your subjects. You can still save without a link.</p>
  if (subjects.data.length === 0) {
    return <p className="text-sm text-slate-500">Add subjects and topics in the Syllabus page to link to them.</p>
  }

  return (
    <div className="grid gap-2 sm:grid-cols-2">
      <select
        value={subjectId}
        onChange={(e) => onChange({ subjectId: e.target.value, topicId: '' })} // a new subject clears the old topic
        aria-label="Subject"
        className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500"
      >
        <option value="">{noSubjectLabel}</option>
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
        value={topicId}
        onChange={(e) => onChange({ subjectId, topicId: e.target.value })}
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
