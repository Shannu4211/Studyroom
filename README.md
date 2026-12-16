# Virtual Study Room

A study room for government-exam preparation (UPSC, state Group exams and others): syllabus tracker, notes, daily planner, focus timer with stats, spaced-repetition revision, resource library, current affairs and mock test tracker. Every user has their own account and sees only their own data. It runs on free tiers only (₹0 a month).

```
studyroom/
├── backend/                 FastAPI + MongoDB (Python 3.12+)
│   ├── app/
│   │   ├── main.py          create_app(): CORS, size limit, routes, /api/health
│   │   ├── core/            settings, database + indexes, security (JWT), rate limits, shared helpers
│   │   ├── schemas/         request / response models, one file per feature
│   │   └── routes/          API endpoints, one file per feature
│   └── tests/               pytest, with a fake in-memory MongoDB (no Atlas needed)
└── frontend/                React + Vite + Tailwind CSS v4
    ├── public/              _redirects (page refresh) and _headers (security headers)
    └── src/
        ├── api/             Axios client (token, retries while the server wakes up), one file per feature
        ├── context/         logged-in user, focus timer
        ├── components/      reusable UI
        ├── pages/           one page per feature
        └── utils/           small helpers (with `npm test` tests)
```

## API

| Method | URL | Auth | What it does |
|---|---|---|---|
| POST | `/api/auth/register` | – | Create an account (JSON: name, email, password of at least 8 characters, target_exam) |
| POST | `/api/auth/login` | – | Form data `username`(=email), `password` → returns a JWT |
| GET | `/api/auth/me` | Bearer | Returns the logged-in user |
| PATCH | `/api/auth/me` | Bearer | Edit `name` and `target_exam` (`null` or `""` clears the target exam) |
| POST | `/api/auth/change-password` | Bearer | `{current_password, new_password}` → returns a new token. Every other device is logged out. |
| POST | `/api/auth/delete-account` | Bearer | `{password, confirm: "DELETE"}` → deletes the account and all its data |
| GET | `/api/auth/sessions` | Bearer | Devices you are logged in on (`current` marks this one) |
| DELETE | `/api/auth/sessions/{id}` | Bearer | Log one device out |
| POST | `/api/auth/logout` | Bearer | Log out this device (the token stops working) |
| POST | `/api/auth/logout-others` | Bearer | Log out every other device → returns a new token |
| GET | `/api/auth/features` | – | `{password_reset, reminders}`: which optional features are set up |
| POST | `/api/auth/forgot-password` | – | `{email}` → emails a 30-minute reset link (same answer for unknown emails; 3 per hour) |
| POST | `/api/auth/reset-password` | – | `{token, new_password}` → new password; every device is logged out |
| GET | `/api/export` and `/api/export/mock-tests.csv` | Bearer | Download all your data as JSON / your mock tests as CSV (10 per hour) |
| GET | `/api/search?q=` | Bearer | Search topics, notes, resources, current affairs, tasks and mock tests (5 per kind) |
| GET / POST, PATCH / DELETE | `/api/pyqs`, `/api/pyqs/{id}` | Bearer | Previous-year questions (question text or `question_no` required; optional official `paper_url`): filters `q`, `year`, `status`, `redo`, `subject_id`, `topic_id`; counts by result |
| GET | `/api/health` | – | Health check (used to keep Render awake, and by the app to wake it up) |

Security in short: passwords are hashed with Argon2; a login lasts 7 days; failed logins are limited (5 per email and 20 per IP address in 15 minutes); sign-ups are limited to 10 per IP address per hour; requests over 1 MB are refused; CORS only allows the website addresses in `CORS_ORIGINS`; in production `/docs` is hidden and a weak `JWT_SECRET` stops the server from starting.

**Syllabus (Phase 2)**: all need a Bearer token, and each user only sees their own data.

| Method | URL | What it does |
|---|---|---|
| GET / POST | `/api/exams` | List exams (with progress) / create one (`name`, optional `exam_date` as `YYYY-MM-DD`) |
| PATCH / DELETE | `/api/exams/{id}` | Edit / delete the exam **and all its subjects and topics** |
| POST | `/api/exams/{id}/duplicate` | Copy the exam with its subjects and topics (no progress copied). Optional `name`. |
| GET | `/api/exams/{id}/outline` | The syllabus as text: `# Subject` lines, one topic per line |
| POST | `/api/exams/{id}/import` | `{text, preview}`: add subjects and topics from that text; existing ones are reused / skipped |
| GET | `/api/catalog/exams` | Exam library: ready-made syllabi (UPSC, SSC, Banking, Railways, Defence). `added_exam_id` = your exam made from it |
| GET | `/api/catalog/exams/{catalog_id}` | One library exam: pattern (stages, papers, marks, negative marking), official links, full syllabus with free official study `materials` per topic (NCERT, NIOS, IGNOU eGyanKosh, NPTEL, CBSE only), recommended `books` (level, subject, free official `url` if any, `saved`), `pattern_history` (newest first) and official `past_papers` (with `total_marks` / `total_questions` / `duration_min` from the pattern) |
| POST | `/api/catalog/exams/{catalog_id}/books/save` | `{title, subject_id?}`: save a recommended book to Resources, **at most once per user** (unique index on `user_id + book_key`); again → `created: false` and only the exam tag is added |
| POST | `/api/catalog/exams/{catalog_id}/add` | `{name?, exam_date?}`: copy it into your exams (all topics "not started"). Counts toward the 20-exam limit |
| GET / POST | `/api/exams/{id}/library-update` | For an exam added from the library: what changed in the official syllabus since you added it (`notes`, `added`, `removed`, `renamed`, only what affects your copy) / apply the picked changes `{add, rename, remove}` (empty = dismiss). Either way your copy is then up to date. Exams also return `catalog_version` and `update_available` |
| GET / POST | `/api/exams/{id}/subjects` | List subjects (with progress) / create one |
| PATCH / DELETE | `/api/subjects/{id}` | Rename / delete the subject **and its topics** |
| POST | `/api/exams/{id}/subjects/reorder` and `/api/subjects/{id}/topics/reorder` | `{ids}`: every item in the new order (anything missing or extra is refused) |
| GET / POST | `/api/subjects/{id}/topics` | List topics / create one |
| PATCH / DELETE | `/api/topics/{id}` | Change `name`, `status` (`not_started`, `in_progress`, `done`) or `priority` (`high`, `medium`, `low`) / delete |

- Progress = done topics ÷ total topics (only `done` counts). It is calculated on every request, not stored.
- Limits (to stay inside the free 512 MB): 20 exams per user, 50 subjects per exam, 500 topics per subject.
- The exam library lives in `backend/app/catalog/<id>.json` (one file per exam, shipped with the code, not in MongoDB).
  The server checks every file at start-up and refuses to start if one is broken. To update a syllabus: edit the file,
  raise `version` by 1, set `last_verified` to today, add a `changelog` entry for the new version (`version`, `date`,
  `summary`, and the topics `added`, `removed` and `renamed` as `{subject, topic}` / `{subject, old, new}`), run `pytest -q`.
  Use `renamed` for a renamed topic, so users keep their progress. Users who added the exam earlier then see the changes.
- Topic priority: each topic returns `priority` (your own choice, else the library's suggestion, else `null`),
  `priority_suggested` (true = only a suggestion) and `pyq_count` (your PYQs linked to it). Suggestions come from
  `high_priority` / `low_priority` lists per subject in the library files (other topics = Medium); they're worked out
  when topics are read, never stored, so older library copies get them too.
- `GET /api/subjects` lists all your subjects (with the exam name). The Notes page uses it for dropdowns.

**Notes (Phase 3)**: all need a Bearer token, and each user only sees their own notes.

| Method | URL | What it does |
|---|---|---|
| GET | `/api/notes` | List notes, pinned first then newest edit. Filters: `q` (title or tag), `tag`, `subject_id`, `topic_id`, `pinned`. Paging: `skip`, `limit` (default 20, max 50). Returns `{items, total}` without the full content. |
| POST | `/api/notes` | Create a note (`title`, `content`, `subject_id?`, `topic_id?`, `tags`, `pinned`) |
| GET | `/api/notes/{id}` | One note with its full content |
| PATCH | `/api/notes/{id}` | Change any fields (send only what changed. Autosave uses this) |
| DELETE | `/api/notes/{id}` | Delete a note |

- Limits: note content up to **50,000 characters** of HTML, 200 characters for the title, 10 tags (30 characters each), 1,000 notes per user.
- A note linked to a topic is also linked to that topic's subject. `topics.notes_count` is kept up to date.
- Deleting an exam, subject or topic **keeps the notes** and only removes the link.

**Planner and Dashboard (Phase 4)**: all need a Bearer token, and each user only sees their own data.
Dates are `YYYY-MM-DD`. **The browser sends "today"** (the server runs on UTC, which is 5½ hours behind India).

| Method | URL | What it does |
|---|---|---|
| GET | `/api/tasks?from=&to=` | Tasks from one day to another (both included, at most 31 days). Unfinished first, then high priority first. |
| GET | `/api/tasks/overdue?today=` | Unfinished tasks from before today, oldest first (up to 100) |
| POST | `/api/tasks` | Create a task (`title`, `date`, `priority` = low/medium/high, optional `topic_id`) |
| PATCH | `/api/tasks/{id}` | Change `title`, `date`, `done`, `priority` or `topic_id` (`null` unlinks the topic) |
| DELETE | `/api/tasks/{id}` | Delete a task |
| POST | `/api/tasks/move-unfinished` | Body `{up_to_date, to_date}`: moves every unfinished task dated on or before `up_to_date` to `to_date`. Today → tomorrow, or overdue → today. |
| GET | `/api/dashboard?today=` | Everything for the home page in one call: today's tasks, overdue count, exams (with `days_left` and progress), topics due for revision, and study time (`study`: today, this week, streak and the last 7 days, the same numbers as the Stats tab), and `next_steps`: up to 5 "what to study next" topics, each with `kind` (`revise`, `weak`, `stalled`, `high`) and a `reason` |
| GET | `/api/readiness?today=` | Readiness score of every exam (oldest first): `score` 0-100 and its parts `syllabus` (weighted by priority), `revision` (done topics not overdue), `mocks` (average of the latest 5 mock tests for that exam). Parts without data are `null`, listed in `missing`, and left out of the score. The dashboard's `exams` carry it too. |

- Limits: 100 tasks per day, 10,000 tasks per user.
- Deleting an exam, subject or topic **keeps the tasks** and only removes the topic link.
- "Due for revision" means `next_revision_at` is today or earlier (see the Revision planner below). It is worked out when you ask.

**Focus timer and study stats (Phase 5)**: all need a Bearer token, and each user only sees their own data.

| Method | URL | What it does |
|---|---|---|
| POST | `/api/sessions` | Save a finished session: `minutes`, `started_at`, `ended_at`, `date`, optional `topic_id` or `subject_id`. Sending the same session again is safe (you get `200` and the saved one back). Also sets the topic's `last_studied_at`. |
| GET | `/api/sessions?skip=&limit=` | Recent sessions, newest first (`limit` up to 50), as `{items, total}` |
| DELETE | `/api/sessions/{id}` | Delete a session |
| GET | `/api/stats?today=&range=` | Minutes today / this week (Monday to Sunday) / all time, the streak (current and longest), the last 7 days, and minutes per subject. `range` = `week` (default), `30d` or `all`. |

- `date` is the user's **own local day** (`YYYY-MM-DD`, sent by the browser), because the server runs on UTC and can't tell which day a late-night session belongs to. `today` in the stats URL is sent by the browser for the same reason.
- A session can't end in the future (5 minutes of clock difference is allowed), `minutes` can't be longer than the time between start and end, and one session is at most 480 minutes. Limit: 20,000 sessions per user.
- Streak: a day counts if it has at least one session. Today without a session yet does not break the streak until the day is over.
- Deleting an exam, subject or topic **keeps the sessions**. They count as "No subject" in the stats.

How the timer works:
- It stores **when the phase ends** and works out the time left from the clock, so it stays correct when the tab is in the background or the phone sleeps. It keeps running while you move between pages, and survives a reload.
- Focus ends → the session is saved and the break starts by itself. Break ends → the timer waits for you. Stop saves the whole minutes you really studied (at least 1).
- A finished session that can't be sent (offline, or the free server is still waking up) waits in the browser and is retried, so no study time is lost.
- Timer settings (focus and break minutes, sound) are saved **in this browser**.
- Beeps and background sounds are made in the browser (no audio files). **If a phone screen is locked, the browser pauses the page, so there is no beep until you unlock it.** The time itself is still right.

Run the timer tests (plain JavaScript, no extra packages): `npm test` in `frontend`.

**Revision planner (Phase 6)**: all need a Bearer token, and each user only sees their own data.

How it works: when you mark a topic **done**, its first revision is due the **next day**. Each revision you mark as done schedules the next one **7**, then **30**, then **90** days later, counted from the day you actually revised. After the 4th revision the topic is "fully revised". Moving a topic back from done clears its schedule; marking it done again starts over. Nothing runs in the background: overdue / today / upcoming are worked out each time you ask.

Two fields on each topic:
- `next_revision_at`: the day the next revision is due, as `"YYYY-MM-DD"` in the user's own time zone (or `null`)
- `revision_stage`: revisions finished so far, 0 to 4

| Method | URL | What it does |
|---|---|---|
| PATCH | `/api/topics/{id}` | (existing) Send `today` with `status: "done"` so the first revision lands on the right day. Without it the server's UTC date is used. |
| GET | `/api/revisions?today=&days=&exam_id=` | `overdue` (oldest first), `due_today`, `upcoming` (the next `days` days, 14 by default, up to 90), plus `later_count`, `fully_revised`, `unscheduled` and `truncated` (more than 1,000 to show) |
| POST | `/api/revisions/{topic_id}/done` | Body `{today}`. One revision finished: schedules the next one, or marks the topic fully revised. Can be done early. |
| POST | `/api/revisions/{topic_id}/postpone` | Body `{today, days}` (1 to 30). Moves the revision to today + days; the stage stays the same. |
| POST | `/api/revisions/schedule-existing` | Body `{today, exam_id?}`. Gives every finished topic with no revision date its first revision (tomorrow). Useful for topics finished before the planner existed. |

**Resource library and current affairs (Phase 7)**: all need a Bearer token, and each user only sees their own data.

| Method | URL | What it does |
|---|---|---|
| GET | `/api/resources` | Search `q` (title, note, tags), filter by `type` (pdf / video / website / book / other), `tag`, `subject_id`, `topic_id`. Newest first, `skip` / `limit` (max 50). Returns `{items, total}` with topic and subject names. |
| POST | `/api/resources` | `title`, `url`, `type`, optional `note` (up to 500 chars), `subject_id` / `topic_id`, `tags` |
| PATCH / DELETE | `/api/resources/{id}` | Edit (send only what changed; `null` clears `url` / `note` or unlinks) / delete |
| GET | `/api/current-affairs` | Search `q` (headline, summary, tags), filter by `category`, `tag`, `topic_id`, and a date range `from` / `to` (both included). Newest news day first, `skip` / `limit` (max 50). Includes the linked topic and its subject. |
| POST | `/api/current-affairs` | `date`, `title`, `category`, optional `summary` (plain text, up to 2,000 chars), `source_url`, `tags`, `linked_topic_id` |
| PATCH / DELETE | `/api/current-affairs/{id}` | Edit / delete |

- **Links only, never files.** A link must start with `http://` or `https://` (so a dangerous `javascript:` link can never be saved). Only a **book** can be saved without a link.
- Categories: `polity`, `economy`, `ir`, `environment`, `sci_tech`, `history_culture`, `geography`, `social`, `security`, `schemes`, `reports`, `awards_sports`, `other`. Tags cover anything finer.
- Limits: 2,000 resources and 10,000 current-affairs entries per user, 10 tags each.
- Deleting an exam, subject or topic **keeps** resources and current-affairs entries and only removes the link.

**Mock test tracker (Phase 8)**: all need a Bearer token, and each user only sees their own data.

| Method | URL | What it does |
|---|---|---|
| GET | `/api/mock-tests?exam_id=&skip=&limit=` | Newest test date first, `{items, total}`. Each test includes `score_percent`, `accuracy_percent`, `unattempted`, the exam name and weak subjects. |
| GET | `/api/mock-tests/summary?exam_id=` | Count, average and best score %, latest test, average accuracy %, the last 20 tests for the trend chart (oldest first) and the most frequent weak subjects |
| POST | `/api/mock-tests` | `name`, `date`, `total_marks`, `scored_marks`, `attempted`, `correct`, `wrong`, optional `exam_id`, `total_questions`, `time_taken_min`, `weak_subject_ids` (up to 10 of your subjects), `notes` (up to 2,000 chars) |
| GET | `/api/mock-tests/exams` | Your exams as cards: official paper count, tests logged, last score (nearest exam first) |
| GET | `/api/exams/{id}/papers` | Official past papers of one of your exams with your attempts and noted-question counts |
| PATCH / DELETE | `/api/mock-tests/{id}` | Edit (send only what changed) / delete |

- Score % = scored ÷ total marks. Accuracy % = correct ÷ attempted (empty when nothing was attempted). Both are calculated when you ask, never stored.
- Rules: marks can have decimals; scored marks can be **negative** (negative marking) but not above total marks; `correct + wrong ≤ attempted`; `attempted ≤ total_questions` when it is given. Limit: 2,000 tests per user.
- Deleting an exam **keeps** its mock tests (unlinked). Deleting a subject removes it from the weak-subject lists.

Interactive docs: http://localhost:8000/docs

---

## Step 1 — Create the free MongoDB Atlas database

1. Sign up at https://www.mongodb.com/cloud/atlas and create a **Free (M0)** cluster. Pick the Mumbai region if it's available.
2. **Database Access** → add a user with a password.
3. **Network Access** → add `0.0.0.0/0`. Render's free servers don't have a fixed IP, so this is needed.
4. **Connect → Drivers** → copy the connection string.

## Step 2 — Run the backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate     Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then paste your Atlas URI and a JWT_SECRET
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs to try the API.

Run the tests (no Atlas needed):
```bash
pip install -r requirements-dev.txt
pytest -q
```

## Step 3 — Run the frontend

```bash
cd frontend
npm install
cp .env.example .env        # VITE_API_URL=http://localhost:8000
npm run dev
```

Open http://localhost:5173, create an account, and you'll land on the dashboard.

---

## Step 4 — Deploy for free

Order: **GitHub → Atlas → Render (backend) → Netlify (frontend) → back to Render for CORS → cron-job.org.**
Free-tier rules change from time to time, so check each provider's pricing page when you sign up.

### 4.1 Push the code to GitHub
One repository with both folders is fine. Check that no `.env` file is included (`.gitignore` already skips it).

### 4.2 MongoDB Atlas (database, free M0)
1. https://www.mongodb.com/cloud/atlas → create a **Free (M0)** cluster. Pick **Mumbai (ap-south-1)** if offered, close to your users and to Render's Singapore region.
2. **Database Access** → Add user → username + a long random password → role "Read and write to any database".
3. **Network Access** → Add IP address → `0.0.0.0/0` (allow from anywhere). Render's free servers have no fixed IP, so this is needed; the user + password still protect the database.
4. **Connect → Drivers** → copy the connection string, e.g.
   `mongodb+srv://studyroom:<password>@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority`
   Replace `<password>` (if it has special characters like `@` or `/`, URL-encode them).

The app creates all its collections and indexes by itself when it starts.

### 4.3 Render (backend, free web service)
1. https://render.com → **New → Web Service** → connect your GitHub repo.
2. Settings:

   | Setting | Value |
   |---|---|
   | Root Directory | `backend` |
   | Runtime | Python |
   | Build Command | `pip install -r requirements.txt` |
   | Start Command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
   | Instance Type | **Free** |
   | Region | Singapore (closest to India) |

3. **Environment** variables:

   | Name | Value |
   |---|---|
   | `PYTHON_VERSION` | `3.12.8` (any 3.12.x or newer) |
   | `APP_ENV` | `production` |
   | `MONGODB_URI` | your Atlas connection string |
   | `MONGODB_DB` | `studyroom` |
   | `JWT_SECRET` | a random 64-character value: run `python -c "import secrets; print(secrets.token_hex(32))"` and paste the output. **Never share it.** Changing it later logs everyone out. |
   | `JWT_EXPIRE_MINUTES` | `10080` (7 days) |
   | `CORS_ORIGINS` | for now `http://localhost:5173`; you will put your Netlify address here in 4.5 |

4. Deploy. When it is live, open `https://<your-service>.onrender.com/api/health`. You should see `{"status":"ok"}`.
   If the deploy fails with "JWT_SECRET must be at least 32 random characters", the secret is missing or too short: that check is on purpose.

### 4.4 Netlify (frontend)
1. https://app.netlify.com → **Add new site → Import an existing project** → GitHub → your repo.
2. Settings:

   | Setting | Value |
   |---|---|
   | Base directory | `frontend` |
   | Build command | `npm run build` |
   | Publish directory | `frontend/dist` |

3. **Environment variables** → `VITE_API_URL` = your Render address, e.g. `https://studyroom-api.onrender.com` (no slash at the end).
4. Deploy. Your site gets an address like `https://my-studyroom.netlify.app` (you can rename it in Site settings).

Two files in `frontend/public` are deployed with the site:
- `_redirects` makes page refreshes on addresses like `/notes/123` work.
- `_headers` adds security headers (no framing by other sites, a Content-Security-Policy, and long caching for the built files).

**Cloudflare Pages instead of Netlify** (also free, unlimited bandwidth): Workers & Pages → Create → Pages → connect the repo → Framework preset "Vite", Root directory `frontend`, Build command `npm run build`, Output directory `dist`, environment variable `VITE_API_URL`. The same `_redirects` and `_headers` files work there.

(Vercel is not used: its free plan is for non-commercial use only.)

### 4.5 Connect the two
On Render → Environment → set `CORS_ORIGINS` to your website address, e.g. `https://my-studyroom.netlify.app` (several addresses: separate with commas; no `*`, no slash at the end). Save; Render restarts the service.
Now open your website, create an account and log in.

### 4.6 Keep the backend awake (cron-job.org)
A free Render service sleeps after 15 minutes without visitors; the first visit then waits ~30–60 seconds (the app shows "Server is waking up…" and retries by itself).
To avoid that during study hours: https://cron-job.org → create a free account → **Create cronjob** → URL `https://<your-service>.onrender.com/api/health` → every **10 minutes** → save.
Tip: limit it to the hours you study (e.g. 6:00–24:00 IST) to save free hours.

### 4.7 Free-tier check

| Service | Free limit (check their site, it can change) | How this app stays inside it |
|---|---|---|
| MongoDB Atlas M0 | 512 MB storage | Only text and links are stored, never files. Every list has a per-user limit (e.g. notes up to 50,000 characters and 1,000 per user; current affairs 2,000 characters and 10,000 per user). A very active user writes roughly 5–20 MB a year, so the client and a few friends fit for years. Check usage in Atlas → Metrics. |
| Render free web service | Sleeps after 15 min idle; a monthly allowance of free instance hours (about 750) | One service only. Kept awake ~24/7 it uses about 720–745 hours a month, so don't add a second always-on free service. Limiting the cron job to study hours leaves room. |
| Netlify free | Bandwidth and build-minute allowances | The built site is ~300 KB to download (the note editor loads only when needed); builds take under a minute. |
| Cloudflare Pages free | Unlimited bandwidth, a monthly build allowance | Same as above. |
| cron-job.org | Free | One job every 10 minutes. |

No paid service, no background workers: revisions, streaks and stats are worked out when you open the page.

### 4.8 After deploying
- Back up now and then: Atlas M0 has no automatic backups. With the MongoDB Database Tools: `mongodump --uri "<your MONGODB_URI>" --out backup-2027-03-10`.
- Updating: push to GitHub; Render and Netlify rebuild by themselves. If a page shows "Something went wrong" right after an update, press **Reload**.

### 4.9 Daily reminders (optional, free)
Reminders use **web push**: no email service and no extra account. They stay switched off until you do this once.
1. On your computer: `cd backend`, activate the venv, run `python scripts/generate_vapid_keys.py`. It prints two lines.
2. Render → studyroom-api → **Environment** → add:

   | Name | Value |
   |---|---|
   | `VAPID_PUBLIC_KEY` | the first line's value |
   | `VAPID_PRIVATE_KEY` | the second line's value (**secret**: never commit or share it) |
   | `VAPID_SUBJECT` | `mailto:` + your email, e.g. `mailto:you@gmail.com` |
   | `CRON_SECRET` | any long random text, e.g. from `python -c "import secrets; print(secrets.token_hex(24))"` |

3. cron-job.org → edit your job (or create one): URL `https://<your-service>.onrender.com/api/reminders/run`,
   method **POST**, every **15 minutes**, and under *Advanced → Headers* add `X-Cron-Key` = your `CRON_SECRET`.
   This one job also keeps the backend awake, so it can replace the `/api/health` ping.
4. In the app: **Profile → Daily reminder** → choose a time → **Turn on for this device** → **Send a test**.
   On iPhone, reminders only work in the installed app (Add to Home Screen, iOS 16.4 or newer).

### 4.10 Forgot password emails (optional, free)
Uses **Brevo** (free plan: 300 emails a day, no credit card, no domain needed). Render's free plan blocks normal
email (SMTP), so the app uses Brevo's HTTP API. Until this is set up, the login page has no "Forgot password?" link.
1. Sign up at brevo.com → **Senders, domains & dedicated IPs → Senders** → add and verify your own email (e.g. your Gmail).
2. **SMTP & API → API keys** → **Generate a new API key** → copy it (**secret**).
3. Render → studyroom-api → **Environment** → add:

   | Name | Value |
   |---|---|
   | `BREVO_API_KEY` | the key from step 2 (**secret**: never commit or share it) |
   | `MAIL_FROM` | the sender email you verified in step 1 |
   | `MAIL_FROM_NAME` | `Study Room` (the name people see) |
   | `FRONTEND_URL` | your Netlify address, e.g. `https://my-studyroom.netlify.app` (the email link points here) |

4. Check: log out → **Forgot password?** → your email → open the link → choose a new password.
   Mails from a Gmail address sent through Brevo may land in spam at first.

---

## Done: Phase 2 (App layout + Syllabus Tracker)
- Sidebar layout (hamburger menu on phones) around all logged-in pages.
- Syllabus page: exams → subjects → topics, with quick status change and progress bars.
- No new environment variables or setup steps. Just `pip install -r requirements.txt` and `npm install` as before.

## Done: Phase 3 (Notes)
- Rich-text editor with [TipTap](https://tiptap.dev) (free, open source): bold, italic, underline, headings, lists, quote, code and links.
- Autosave 1.5 seconds after you stop typing. It also saves when you switch tabs or leave the page.
- Notes list with search, subject filter, tag filter, pinned-first and "Load more".
- The editor is loaded only when you open a note, so the rest of the app stays fast.
- New packages (run `npm install` in `frontend`): `@tiptap/react`, `@tiptap/starter-kit`, `@tiptap/pm`. No new backend packages or environment variables.

## Done: Phase 4 (Daily Planner + real Dashboard)
- Planner with a Day view (add, tick off, edit, delete, "move unfinished to tomorrow", overdue list) and a Week view (Monday to Sunday).
- Dashboard with an exam countdown, today's tasks, syllabus progress and topics due for revision.
- No new packages or environment variables.

## Done: Phase 5 (Focus Timer + Study Stats)
- Pomodoro timer (25 min focus / 5 min break by default, both configurable) with Pause, Resume and Stop. It shows in the tab title and in a chip on every page while it runs.
- Pick a topic before you start, to see your time per subject.
- Stats tab: today, this week, streak, last 7 days, time per subject (simple bar charts, no chart library) and a list of recent sessions you can delete.
- Optional beep, browser notification, and background sound (rain, brown or white noise).
- No new packages or environment variables.

## Done: Phase 6 (Revision Planner)
- Topics marked done come back for revision after 1, 7, 30 and 90 days.
- Revision page with Overdue / Due today / Upcoming, an exam filter and a "how far ahead" choice. "Done ✓" schedules the next revision.
- Syllabus topics show a chip like "🔁 Revise 12 Mar" or "✓ Fully revised". The Dashboard card shows what is due.
- A one-click "Schedule them" for topics finished before this phase.
- No new packages or environment variables.

## Done: Phase 7 (Resource Library + Current Affairs)
- Resources page: save links to PDFs, videos, websites and books (books may have no link), with a note, subject / topic and tags. Search, type chips, subject and tag filters. The type is guessed from the link (a YouTube link becomes "Video").
- Current Affairs page: daily news notes grouped by day, with a category, summary, source link, tags and an optional syllabus topic. Search, category, date-range and tag filters. The add form stays open for quick entry of several items.
- No new packages or environment variables.

## Done: Phase 8 (Mock Test Tracker)
- Mock Tests page: add tests with live score % and accuracy %, tap-to-select weak subjects, and notes.
- Summary cards, a score / accuracy trend chart (plain SVG, no chart library) and "most often weak" subjects. Exam filter.
- No new packages or environment variables.

## Done: Phase 9 (Polish + Deploy)
- Profile page: edit your name and target exam, change your password (other devices are logged out).
- Sleeping server: the app pings `/api/health` when it opens, shows "Server is waking up…", and retries reads for about a minute. Saves are not retried automatically (they could be saved twice); they ask you to try again.
- An expired login sends you to the login page with a message. A sleeping server never logs you out.
- A friendly 404 page and an error screen (with Reload) instead of a blank page.
- Security: rate limits, 1 MB request limit, stricter CORS, token versions, production checks, security headers. New setting: `APP_ENV`.
- Full deployment guide above.

## Adding a feature later
Each feature follows the same pattern:
`schemas/<feature>.py` → `routes/<feature>.py` (use `Depends(get_current_user)` and always filter by `user_id`) → register it in `main.py` → `tests/test_<feature>.py` (include a "user A can't see user B's data" test) → `frontend/src/api/<feature>.js` → `frontend/src/pages/<Feature>.jsx`.
