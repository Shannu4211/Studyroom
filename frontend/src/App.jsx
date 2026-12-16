import { lazy, Suspense, useEffect } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { pingServer } from './api/client'
import { AuthProvider } from './context/AuthContext'
import { TimerProvider } from './context/TimerContext'
import AppLayout from './components/AppLayout'
import ErrorBoundary from './components/ErrorBoundary'
import ProtectedRoute from './components/ProtectedRoute'
import ServerWakeBanner from './components/ServerWakeBanner'
import { LoadingState } from './components/StateViews'
import CurrentAffairs from './pages/CurrentAffairs'
import Dashboard from './pages/Dashboard'
import ExamDetail from './pages/ExamDetail'
import ExamLibrary from './pages/ExamLibrary'
import ForgotPassword from './pages/ForgotPassword'
import LibraryExam from './pages/LibraryExam'
import Login from './pages/Login'
import MockTestExam from './pages/MockTestExam'
import MockTests from './pages/MockTests'
import NotFound from './pages/NotFound'
import Notes from './pages/Notes'
import Planner from './pages/Planner'
import Profile from './pages/Profile'
import Pyqs from './pages/Pyqs'
import Register from './pages/Register'
import ResetPassword from './pages/ResetPassword'
import Resources from './pages/Resources'
import Review from './pages/Review'
import Revision from './pages/Revision'
import Search from './pages/Search'
import Syllabus from './pages/Syllabus'
import Timer from './pages/Timer'

const NoteEditor = lazy(() => import('./pages/NoteEditor'))

export default function App() {
  // Start waking the free server the moment the app opens, even before you log in.
  useEffect(() => {
    pingServer()
  }, [])

  return (
    // The outer error boundary is a last safety net if something outside the pages crashes.
    <ErrorBoundary>
      <AuthProvider>
        <ServerWakeBanner />
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route path="/forgot-password" element={<ForgotPassword />} />
            <Route path="/reset-password" element={<ResetPassword />} />

            {/* Every page inside this route is wrapped in the login check + the sidebar layout.
                TimerProvider sits above the pages, so the focus timer keeps running while you move around. */}
            <Route
              element={
                <ProtectedRoute>
                  <TimerProvider>
                    <AppLayout />
                  </TimerProvider>
                </ProtectedRoute>
              }
            >
              <Route index element={<Dashboard />} />
              <Route path="syllabus" element={<Syllabus />} />
              {/* "library" is a fixed word, so React Router picks it before the :examId pattern below. */}
              <Route path="syllabus/library" element={<ExamLibrary />} />
              <Route path="syllabus/library/:catalogId" element={<LibraryExam />} />
              <Route path="syllabus/:examId" element={<ExamDetail />} />
              <Route path="planner" element={<Planner />} />
              <Route path="timer" element={<Timer />} />
              <Route path="revision" element={<Revision />} />
              <Route path="resources" element={<Resources />} />
              <Route path="current-affairs" element={<CurrentAffairs />} />
              <Route path="mock-tests" element={<MockTests />} />
              <Route path="mock-tests/:examId" element={<MockTestExam />} />
              <Route path="pyqs" element={<Pyqs />} />
              <Route path="review" element={<Review />} />
              <Route path="profile" element={<Profile />} />
              <Route path="search" element={<Search />} />
              <Route path="notes" element={<Notes />} />
              {/* The editor is loaded on demand: TipTap is big and only this page needs it. */}
              <Route
                path="notes/:noteId"
                element={
                  <Suspense fallback={<LoadingState text="Loading editor…" />}>
                    <NoteEditor />
                  </Suspense>
                }
              />
              {/* Any other address: a friendly "page not found" (inside the layout, so the menu still works). */}
              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ErrorBoundary>
  )
}
