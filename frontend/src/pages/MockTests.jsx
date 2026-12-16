import { Link } from 'react-router-dom'
import { papersApi } from '../api/papers'
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews'
import { useFetch } from '../hooks/useFetch'
import { daysLeft, daysLeftText, formatDay } from '../utils/dates'
import { formatPercent } from '../utils/mockTests'

// Page: Mock Tests (update #24). It starts from YOUR exams: click one to see its official past papers,
// solve a paper, then log your score. Your scores, trend and weak subjects live on each exam's page.
export default function MockTests() {
  const { data, loading, error, reload } = useFetch(papersApi.mockExams)
  const exams = data?.exams ?? []
  const totalTests = exams.reduce((sum, e) => sum + e.tests, 0) + (data?.other_tests ?? 0)

  return (
    <div>
      <h1 className="text-2xl font-semibold">Mock Tests</h1>
      <p className="mt-1 text-sm text-slate-500">
        Pick an exam, open an official past paper, solve it, and log your score to see how you are improving.
      </p>

      <div className="mt-6">
        {loading && <LoadingState text="Loading your exams…" />}
        {!loading && error && <ErrorState message={error} onRetry={reload} />}

        {!loading && !error && exams.length === 0 && (
          <EmptyState
            title="No exams yet"
            hint="Add an exam first: the Exam library has ready-made ones, with official past papers where the exam body publishes them."
          />
        )}
        {!loading && !error && exams.length === 0 && (
          <div className="mt-4 text-center">
            <Link to="/syllabus/library" className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700">
              📖 Open the Exam library
            </Link>
          </div>
        )}

        {!loading && !error && exams.length > 0 && (
          <>
            <div className="grid gap-4 md:grid-cols-2">
              {exams.map((exam) => (
                <ExamCard key={exam.exam_id} exam={exam} />
              ))}
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-sm">
              <Link to="/mock-tests/all" className="text-indigo-600 hover:underline">
                All my tests{totalTests > 0 ? ` (${totalTests})` : ''} →
              </Link>
              <Link to="/syllabus/library" className="text-slate-500 hover:text-indigo-600">
                📖 Add another exam from the library
              </Link>
            </div>
            {data.other_tests > 0 && (
              <p className="mt-2 text-xs text-slate-400">{data.other_tests} of your tests aren't linked to an exam, so they only show under "All my tests".</p>
            )}
          </>
        )}
      </div>
    </div>
  )
}

// One of your exams: how many official papers it has and how your tests are going.
function ExamCard({ exam }) {
  const hasPapers = exam.paper_count > 0
  return (
    <Link
      to={`/mock-tests/${exam.exam_id}`}
      className="block rounded-2xl border border-slate-200 bg-white p-5 transition hover:border-indigo-300 hover:shadow-sm"
    >
      <h2 className="truncate text-lg font-medium text-slate-800">{exam.name}</h2>
      {exam.exam_date && (
        <p className="mt-0.5 text-sm text-slate-500">
          {formatDay(exam.exam_date)} ·{' '}
          <span className={daysLeft(exam.exam_date) < 0 ? 'text-slate-400' : 'font-medium text-indigo-600'}>{daysLeftText(exam.exam_date)}</span>
        </p>
      )}
      <ul className="mt-3 space-y-1 text-sm">
        <li className={hasPapers ? 'text-slate-700' : 'text-slate-400'}>
          📄 {hasPapers ? `${exam.paper_count} official past papers` : 'No official past papers'}
        </li>
        <li className={exam.tests > 0 ? 'text-slate-700' : 'text-slate-400'}>
          ✍{' '}
          {exam.tests > 0
            ? `${exam.tests} ${exam.tests === 1 ? 'test' : 'tests'} logged · last ${formatPercent(exam.last_score_percent)} on ${formatDay(exam.last_test_date)}`
            : 'No tests logged yet'}
        </li>
      </ul>
      <p className="mt-3 text-sm font-medium text-indigo-600">{hasPapers ? 'Open papers →' : 'Open →'}</p>
    </Link>
  )
}
