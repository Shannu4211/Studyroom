# Project Brief: Virtual Study Room

Paste this whole file into Claude Code from the project root, or save it as `CLAUDE.md` in the project root so Claude Code reads it on every session.

---

## 1. Who I am and how to work with me

- I'm a **fresher backend developer**: B.Tech CSE (AIML). I'm comfortable with **Python, FastAPI, MongoDB and PostgreSQL**. I'm **new to React**.
- Explain what you build in **simple English**: short points, no long paragraphs.
- For frontend code, add short comments that explain the React parts (hooks, state, props), so I can learn from it.
- **Work one phase at a time.** For each phase:
  1. Read the existing code first.
  2. Show me a **short plan**: the data models, API endpoints, pages and files you'll create or change. Wait for my OK.
  3. Build it, write tests, and run the tests and the frontend build.
  4. Give me a short summary: what changed, how to try it, and anything I need to set up.
  5. **Stop and wait for my review** before starting the next phase.
- If something is unclear or there are two good options, **ask me** instead of guessing.
- Don't change the stack or add paid services without asking.

## 2. The problem

My client is preparing for **Indian government exams**: UPSC, state "Group" exams and others. He wants a website that feels like a **virtual study room**, where **all his preparation lives in one place**: syllabus, notes, plans, study time, resources, revision and mock test scores.

**Users:** my client plus **a few friends**. Every user has their own account, and **each user sees only their own data.** It's not a public product yet, but don't make choices that would block that later.

**Syllabus:** **no pre-filled exam syllabus.** Each user creates their own exams → subjects → topics. (A "duplicate/import" feature can come later.)

## 3. The main rule: ₹0 running cost

Everything must stay on free tiers:

| Layer | Choice | Free-tier limit to respect |
|---|---|---|
| Frontend | React + Vite + Tailwind CSS v4, React Router v7, Axios | — |
| Frontend hosting | **Netlify** or **Cloudflare Pages** (not Vercel: its free plan is non-commercial only) | — |
| Backend | **FastAPI** (Python 3.12+) | — |
| Backend hosting | **Render free web service** | Sleeps after 15 min idle, then a ~30–60 s cold start. Kept awake with cron-job.org pinging `/api/health` |
| Database | **MongoDB Atlas M0** (single database, no Postgres) | **512 MB total**: store text and metadata only, never files |
| Auth | JWT (PyJWT) + Argon2 hashing (pwdlib), built in FastAPI | — |
| Files (PDFs, images) | **Store links first** (Google Drive, YouTube, websites). Optional later: Cloudinary free tier | Don't store file bytes in MongoDB |
| Code | GitHub | — |

What this means for the code:
- Keep the documents small. Paginate lists and add indexes on `user_id` plus common filters.
- The frontend must handle a sleeping backend gracefully, with a "Server is waking up…" message and a retry.
- No background workers or paid cron jobs. Calculate things like "topics due for revision" **at query time**.

## 4. What already exists (Phase 1: DONE)

```
studyroom/
├── backend/
│   ├── app/
│   │   ├── main.py            FastAPI app, CORS, lifespan, /api/health
│   │   ├── core/config.py     pydantic-settings, reads .env
│   │   ├── core/database.py   pymongo AsyncMongoClient; connect()/disconnect()/get_db(); unique index on users.email
│   │   ├── core/security.py   pwdlib Argon2, create_access_token(), get_current_user() dependency
│   │   ├── schemas/user.py    UserCreate, UserOut, Token, user_to_out()
│   │   └── routes/auth.py     POST /api/auth/register, POST /api/auth/login (OAuth2 form), GET /api/auth/me
│   ├── tests/                 pytest + conftest.py that swaps MongoDB for an async wrapper over mongomock
│   ├── requirements.txt / requirements-dev.txt / pytest.ini / .env.example
└── frontend/
    ├── src/api/client.js      Axios instance with JWT interceptor, errorMessage(), authApi
    ├── src/context/AuthContext.jsx   user, loading, login, register, logout (token in localStorage)
    ├── src/components/        ProtectedRoute, AuthLayout (Field, SubmitButton, ErrorBox)
    ├── src/pages/             Login, Register, Dashboard (placeholder cards for upcoming features)
    └── public/_redirects      SPA fallback for Netlify/Cloudflare
```

The user document has: `_id, name, email, password_hash, target_exam, created_at`.

**Note for tests:** `tests/conftest.py` wraps mongomock in async methods (`insert_one`, `find_one`, `create_index`, `delete_many`). When new routes use more methods (`find` with cursors, `update_one`, `delete_one`, `count_documents`, `aggregate`), **extend this wrapper**, or switch to a cleaner approach and explain why.

## 5. Conventions to follow

**Backend**
- One feature = `app/schemas/<feature>.py` + `app/routes/<feature>.py` + `tests/test_<feature>.py`. Register the router in `main.py`.
- **Every** feature route uses `user = Depends(get_current_user)`, and **every** query filters by `user_id`. A user must never read or change another user's data. Write a test for this in each feature.
- Store `user_id` as an ObjectId. Return `id` as a string. Use UTC datetimes, and plain `YYYY-MM-DD` strings for "date-only" fields like plan dates.
- Validate ObjectIds in path params (bad id → 404, not 500).
- Use the REST prefix `/api/<feature>`. Errors use `HTTPException` with clear messages.
- Create indexes in `database.connect()`.
- If a shared helper (like a pagination helper or an ObjectId helper) is needed, put it in `app/core/`.

**Frontend**
- One page per feature in `src/pages/`, API functions in `src/api/<feature>.js`, and reusable UI in `src/components/`.
- Use a shared app layout with a **sidebar** (desktop) / **bottom or hamburger nav** (mobile): Dashboard, Syllabus, Notes, Planner, Timer, Resources, Revision, Mock Tests, Current Affairs.
- Mobile-friendly. My client will often study from his phone.
- Keep it calm, clean and distraction-free. It's a study room. Follow the existing indigo/slate Tailwind style.
- Every list needs loading, empty and error states.
- Keep dependencies minimal. Ask before adding a big library.

## 6. Build plan (one phase at a time, stop after each)

### Phase 2 — App layout + Syllabus Tracker
- App layout with sidebar navigation. Move Dashboard into it.
- **Exams → Subjects → Topics**, all user-created.
  - `exams`: `user_id, name, exam_date (optional), created_at`
  - `subjects`: `user_id, exam_id, name, order`
  - `topics`: `user_id, subject_id, name, status (not_started | in_progress | done), notes_count, last_studied_at, next_revision_at, order`
- Full CRUD, and quick status change from the list.
- Progress % per subject and per exam.
- Deleting an exam or subject asks for confirmation and removes its children.

### Phase 3 — Notes
- Notes linked to an optional topic or subject: `user_id, title, content (HTML from the editor), subject_id?, topic_id?, tags[], pinned, created_at, updated_at`
- A rich-text editor (suggest **TipTap**, and ask me before adding it). Add autosave with debounce.
- Search by title/tag, filter by subject, and pinned notes first.
- Limit note size so we stay under 512 MB. Suggest a sensible limit.

### Phase 4 — Daily Planner + real Dashboard
- `tasks`: `user_id, title, date (YYYY-MM-DD), done, topic_id?, priority, created_at`
- Today view, move unfinished tasks to tomorrow, and a simple week view.
- Dashboard with real data: today's tasks, syllabus progress, a "days left to exam" countdown, and topics due for revision.

### Phase 5 — Focus Timer + Study Stats
- A Pomodoro timer (25/5 default, configurable) that runs on the frontend and keeps working when you switch tabs.
- When a session ends, it's saved to `study_sessions`: `user_id, topic_id?, subject_id?, minutes, started_at, ended_at`
- Stats: hours today/this week, a **daily streak**, and hours per subject (a simple chart; ask before adding a chart library, e.g. Recharts).
- Optional: an ambient sound toggle using free audio links.

### Phase 6 — Revision Planner (spaced repetition)
- When a topic is marked **done**, schedule revisions at **+1, +7, +30 days** (and then +90).
- A "Due today / Overdue / Upcoming" list. Marking a revision done moves it to the next interval.
- Calculated at query time from `next_revision_at` and `revision_stage`. No background jobs.

### Phase 7 — Resource Library + Current Affairs
- `resources`: `user_id, title, url, type (pdf | video | website | book | other), subject_id?, topic_id?, tags[], created_at` (links only).
- `current_affairs`: `user_id, date, title, summary, category (polity, economy, IR, environment, sci-tech, etc.), tags[], source_url?, linked_topic_id?`
- Search and filters for both.

### Phase 8 — Mock Test Tracker
- `mock_tests`: `user_id, exam_id?, name, date, total_marks, scored_marks, attempted, correct, wrong, time_taken_min?, notes`
- Auto-calculated accuracy %, a score trend chart, and a "weak subjects" note per test.

### Phase 9 — Polish + Deploy
- A profile page: edit name and target exam, change password.
- Handle the backend's sleep and cold start in the UI. Polish the 404 page and error boundary.
- Run a security review: CORS, JWT expiry, rate limits on login (simple, in-memory is fine), and input limits.
- Update the README with full deployment steps for Render + Netlify + Atlas + cron-job.org. Check that free-tier limits are respected.

## 7. Done means

- Backend tests pass (`pytest -q`), including the "user A can't see user B's data" test.
- `npm run build` and `npm run lint` pass with no errors.
- It works on a phone-width screen.
- The README is updated for anything new: environment variables, setup steps.
- You've given me a short summary in simple English and stopped for my review.

---

**Start now:** read the existing code, then show me your plan for **Phase 2** and wait for my OK.
