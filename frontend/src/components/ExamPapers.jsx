import { useCallback } from 'react'
import { Link } from 'react-router-dom'
import { papersApi } from '../api/papers'
import { useFetch } from '../hooks/useFetch'
import PastPapers from './PastPapers'
import { ErrorState, LoadingState } from './StateViews'

// The official past papers of ONE OF YOUR exams, with your own scores and noted questions on each paper
// (update #24). Used on the Mock Tests, PYQs and exam pages.
// Props:
//   examId       your exam's id
//   refreshKey   change it (e.g. a counter) to reload after you logged a score or noted a question
//   onLogScore, onNote   see PastPapers (leave one out to hide its button)
//   onLoaded(data)       optional: called with the loaded papers, e.g. so the page can show the exam's name
export default function ExamPapers({ examId, refreshKey = 0, onLogScore, onNote }) {
  const fetcher = useCallback(() => papersApi.forExam(examId), [examId])
  const { data, loading, error, reload } = useFetch(fetcher, refreshKey)

  if (error) return <ErrorState message={error} onRetry={reload} />
  // Reloading after a change keeps showing the old list (data stays), so there is no flicker.
  if (loading && !data) return <LoadingState text="Loading past papers…" />
  if (!data) return null

  if (data.papers.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white px-4 py-5 text-sm text-slate-600">
        {data.catalog_id ? (
          <>
            <p className="font-medium text-slate-700">No official past papers to link for this exam.</p>
            <p className="mt-1">
              {data.conducting_body} doesn't keep a permanent public archive of question papers (papers appear for a short time with
              the answer keys). We only link to official sources, so check its website
              {data.official_url && (
                <>
                  {' '}
                  <a href={data.official_url} target="_blank" rel="noreferrer" className="text-indigo-600 hover:underline">
                    official site ↗
                  </a>
                </>
              )}
              . Took a mock or a paper from somewhere else? Log it below.
            </p>
          </>
        ) : (
          <>
            <p className="font-medium text-slate-700">This exam wasn't made from the exam library, so it has no past papers.</p>
            <p className="mt-1">
              <Link to="/syllabus/library" className="text-indigo-600 hover:underline">
                📖 Add the exam from the library
              </Link>{' '}
              to get its official papers (where the exam body publishes them).
            </p>
          </>
        )}
      </div>
    )
  }

  return <PastPapers papers={data.papers} onLogScore={onLogScore} onNote={onNote} />
}
