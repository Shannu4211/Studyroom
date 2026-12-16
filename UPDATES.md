# Updates on the `new_updates` branch: what changed and how to check it

Built on branch `new_updates` (not live yet). Each update is its own commit, so it can be reviewed,
reverted or merged on its own. Test on your laptop: `uvicorn app.main:app --reload` in `backend`,
`npm run dev` in `frontend`, open http://localhost:5173. Your laptop uses the `studyroom_dev` database,
so make a test account there; your real data is not touched.

Automated checks for every update: `pytest -q` in `backend`, `npm test`, `npm run lint` and `npm run build` in `frontend`.

---

## 1. Study time and streak on the Dashboard
- Dashboard has a **Study time** card (second card): today's time, streak, this week, a 7-day chart.
- Check: run a 1-minute focus session on the Timer, then open the Dashboard: "1 min" today, 1-day streak.
- The Dashboard and the Timer's Stats tab show the same numbers (they share one calculation).

## 2. Daily study goal
- **Profile → Daily study goal** (No goal, 30 min ... 12 h).
- With a goal: the Dashboard card shows a progress bar ("25% of your 2 h goal", green "Goal reached" when done),
  the Timer shows "Today: 30 min of 2 h", and the **streak counts only days you reached the goal**.
- Without a goal: everything works as before; the Dashboard card offers "Set a daily goal →".
- Check: set a 30-minute goal, run sessions totalling 30 minutes, watch the bar turn green.

## 3. Download your data
- **Profile → Your data**: "Download all my data (JSON)" and "Mock tests as a spreadsheet (CSV)".
- The JSON has your profile and everything you saved (exams, subjects, topics, notes, tasks, study sessions,
  resources, current affairs, mock tests). Never your password hash. Only your own data.
- The CSV opens in Excel / Google Sheets. Text that looks like a formula is made harmless.
- Limit: 10 downloads per hour.
- Check: download both files and open them.

## 4. Postpone a revision
- On **Revision**, overdue and due-today items have **Tomorrow** and **+3 days** buttons next to **Done ✓**.
- Postponing moves the date only; it is still the same revision (e.g. "Revision 2 of 4").
- Check: mark a topic done, set your computer's date ahead (or wait a day), postpone it, see it move to Upcoming.

## 5. Copy or import a syllabus
- **Syllabus → Copy** on an exam: a new exam "<name> (copy)" with the same subjects and topics, but no progress,
  notes or revisions (good for a new attempt year, or to prepare a syllabus for a friend).
- **Exam page → Import topics**: paste a list, press **Preview**, then **Import**. Format:
  `# Subject` on its own line, then one topic per line (bullets and numbers are removed).
  Existing subjects are reused and existing topics skipped, so importing twice adds nothing.
- **Exam page → Copy as text**: copies the syllabus in the same format. A friend pastes it into Import topics.
- Check: import the example from the box's placeholder, preview it, import it, then Copy it to a second exam.

## 6. Install as an app (PWA)
- The site now has an app icon (open book on indigo), a browser-tab icon, and an app manifest.
- **Android / desktop Chrome**: an **📲 Install app** button appears at the bottom of the sidebar (and on Profile)
  when the browser allows installing. **iPhone**: Safari → Share → Add to Home Screen (steps on Profile).
- After the first visit the app opens fast, and opens even offline (data still needs the internet).
- Only works on the deployed site (https), not on localhost while developing (`npm run dev`).
- Check after deploying: open the site in Chrome on your phone → Install app → open it from the home screen.

## 7. Dark mode
- Follows your phone / computer by default. Change it with the ☀️ 🖥️ 🌙 switch at the bottom of the sidebar,
  or **Profile → Appearance**. Saved per browser.
- Works by giving the app's colour variables dark values, so every page turns dark at once. Code blocks in
  notes stay dark in both modes.
- **Please look through each page in dark mode**: if any text is hard to read, tell me which page and where.
- Check: switch to 🌙, visit Dashboard, Syllabus, Notes (open a note), Planner, Timer, Revision, Resources,
  Current Affairs, Mock Tests and Profile.

## 8. Reorder subjects and topics
- Small **▲ ▼** buttons next to each subject (exam page) and each topic (inside an opened subject).
- Buttons instead of drag-and-drop: dragging is unreliable on phones and would need an extra library.
- The new order is saved at once. If the list changed elsewhere (e.g. another tab), it asks you to reload.
- Check: open an exam, move a subject down, reload the page: the order stays.

## 9. Search across everything
- A **🔍 Search everything…** box at the top of the menu. It searches syllabus topics, notes (title, tags, preview),
  resources, current affairs (headline, summary, tags), planner tasks and mock tests; up to 5 results each.
- Click a result to open it (resources open their link).
- Check: search a word you used in a note and a topic.

## 10. Previous-year question (PYQ) tracker
- New **PYQs** page in the menu: log a question with year, paper, notes and an optional subject / topic.
- Mark each as **Not tried / Correct / Wrong** and **To redo** straight from the list.
- Totals at the top; filter by result, year, "to redo only", or search.
- Included in "Download my data"; deleting a topic / subject keeps the PYQs (just unlinked).
- Check: add 3 PYQs, mark one wrong + to redo, filter "To redo only".

## 11. Marks per subject in a mock test
- In the mock test form: **Marks per subject (optional)** → "+ Add a subject row": pick a syllabus subject
  (or "Other…" and type a section name), then scored / total marks.
- Each test card shows a bar per subject; the summary has **Subject performance**: average % per subject
  across tests, weakest first.
- Rules: each section's scored marks between −total and +total; sections can't add up to more than the test.
- Check: add two tests with Polity and CSAT rows; see Subject performance.

## 12. Weekly review
- New **Weekly review** page in the menu: study time (with ▲/▼ vs last week), days studied, goal days, a 7-day chart,
  tasks done, topics finished, revisions overdue / due, notes written, current affairs and PYQs added, mock test average
  (vs last week). Each box opens its page. ← → to see earlier weeks.
- "Topics finished" and "Notes written" use the server's UTC clock, so one written between midnight and 5:30 am
  (Indian time) counts for the previous day.
- Check: open it after using the app for a few days.

## 13. Daily reminders (web push)
- **Profile → Daily reminder**: pick a time, **Turn on for this device**, **Send a test**. Each day at that time:
  "📚 Time to study: 3 revisions due · 2 tasks planned · 1 h to your daily goal". Tapping it opens the app.
- **Off until you set it up once** (README section 4.9): make two keys with `python scripts/generate_vapid_keys.py`,
  add them plus `VAPID_SUBJECT` and `CRON_SECRET` on Render, and point cron-job.org (every 15 min, POST, header
  `X-Cron-Key`) at `/api/reminders/run`. That job also keeps the server awake.
- New backend package: `pywebpush` (free). Works on Android / desktop browsers and the installed iPhone app (iOS 16.4+).
- Only on the deployed site (needs https and the service worker), not on localhost.
- If the scheduler was down for more than 6 hours past your time, that day's reminder is skipped (no 2 am pings).

## 14. Delete my account
- **Profile → Delete account** (red box at the bottom): type your password and the word DELETE.
  Everything is removed: syllabus, notes, tasks, sessions, revisions, resources, current affairs, mock tests, PYQs,
  reminders and logged-in devices. Can't be undone. Tip: download your data first (Profile → Your data).
- Wrong passwords count toward the same limit as "Change password".
- Check: make a test account, add a few things, delete it, then try to log in with it (should fail).

## 15. Forgot password (email link)
- Login page → **Forgot password?** → email → a link valid for **30 minutes**, usable once. A new request cancels the old link.
  Choosing a new password logs out every device.
- The answer is the same whether or not the email has an account (so nobody can check who is registered). Limits:
  3 requests per hour per email, 10 per IP.
- **Off until you set it up once** (README section 4.10): free Brevo account → `BREVO_API_KEY`, `MAIL_FROM`,
  `MAIL_FROM_NAME`, `FRONTEND_URL` on Render. Until then the "Forgot password?" link is hidden.
- Check: after setting it up, reset your password from the login page; the old password should stop working.

## 16. Devices you are logged in on
- **Profile → Devices**: each login shows as e.g. "Chrome on Android" with when it was last used; "This device" is marked.
  **Log out** one device, or **Log out all other devices**.
- **Log out** in the menu now also ends the login on the server, so a copied token stops working.
- Logins from before this update aren't listed; "Log out all other devices" ends them too.
- Changing the password keeps this device and logs out the rest (as before).
- Check: log in on your phone and laptop, see both in Profile, log the phone out from the laptop, refresh the phone.

## 17. Exam library (ready-made syllabi)
- **Syllabus → 📖 Exam library**: 10 central government exams with their full syllabus, exam pattern (stages, papers,
  marks, time, negative marking), eligibility and links to the official website and notification.
  Filter by category (Civil Services, Defence, SSC, Banking, Railways) or search.
- Open an exam → **+ Add to my exams** (optional name and exam date): copies every subject and topic into your
  exams, all "not started". From then on it's your own exam: tick topics, edit, reorder, add notes, revisions as usual.
- An exam added from the library has a **📖 Exam pattern and official links** link on its page.
- Adding the same exam twice is allowed (e.g. this year's and next year's attempt). It counts toward the 20-exam limit.
- The syllabi are stored as files in `backend/app/catalog/` (no database space used). Each shows its "last checked" date.
- **Recommended books** on every library exam, and on your own exam's page if you added it from the library.
  Tabs: **Beginner / Intermediate / Experienced** (your choice is remembered) and **🆓 Free to read**.
  Free books link only to official sites (NCERT, NIOS, UPSC, Economic Survey, RBI, PRS, PIB); paid books have no link,
  and we never link to pirated copies. **+ Save** adds a book to your Resources (tagged with the exam and level,
  linked to the matching subject when saved from your exam's page).
- **No duplicate books:** each book is stored at most once per user (the server checks, and a unique database index
  backs it up). Saving it again, or from another exam, keeps one copy and only adds that exam's tag.
  Books you saved earlier show "✓ In Resources". Delete it in Resources and you can save it again.
- **Free study material per topic** for all 10 exams: 615 links to 189 official NCERT chapter PDFs (Class 8-12 Maths,
  Science, History, Geography, Polity, Economics, Sociology, Art, Statistics, Accountancy) on 373 topics. In the library they're listed under each topic; on your
  own SSC CGL exam a green **📗 2** chip next to a topic opens its chapters. Every chapter title was checked against
  the PDF itself. (Reasoning, English and Computer topics got their links in update #23.)
- Check: open the library, filter "SSC", open SSC CGL, look through the pattern and syllabus, add it with a date,
  mark a topic done, and see the progress on Syllabus. Back in the library the card says "✓ In your exams".

## 18. Topic priorities (High / Medium / Low)
- Every topic can have a priority tag: **🔴 High**, **🟡 Medium** or **⚪ Low**. Click the tag on a topic row to change it.
- **Suggested priorities** for all 10 library exams, from topic-wise analyses of recent past papers (several sources
  cross-checked per exam). A suggestion has a **dashed** border and says "suggested"; once you pick one yourself it turns
  solid and stays yours (even if you rename the topic). Subjects with no reliable data (essay, interview, skill and physical
  tests, a few specialist papers) have no suggestions rather than a guess.
- Suggestions also appear on exams you added from the library **before** this update (nothing is stored, so no extra space).
- Hand-made exams start with no tags; set them yourself.
- **🎯 PYQs** chip on a topic: how many PYQs you've logged on it. With 3 or more and the topic isn't High yet,
  a **make High?** link sets it in one click.
- **🔴 High priority only** filter on the exam page: open any subject to see just its High topics.
- In the library, topics show their suggested **High** / **Low** tag before you add the exam.
- Check: open your SSC CGL exam (or add it from the library), open Quantitative Aptitude: Percentages shows a dashed
  "High". Change one topic to Low: it turns solid. Log 3 PYQs on a topic and see "🎯 3 PYQs · make High?".

## 19. Past question papers and how the pattern changed
- **📅 How the pattern changed** on every library exam (and on your own exam's page if you added it from the library):
  a timeline of the main changes to the exam pattern, newest first, with the latest one marked **⚠ Latest change**.
  50 changes across the 10 exams, written from the official notices; most link to the official notice
  (upsc.gov.in, ssc.gov.in, ibps.in, sbi.bank.in, rrbcdg.gov.in, pib.gov.in). Ones we couldn't link to an official page have no link.
- **📄 Past question papers**: 90 official UPSC papers from 2022 to 2026, all from upsc.gov.in. Each link was checked to
  open a PDF.
  - CSE: Prelims GS I and CSAT, plus Mains Essay, GS I–IV and English.
  - NDA: Maths and GAT, (I) and (II).
  - CDS: English, GK and Elementary Maths, (I) and (II).
  - SSC, IBPS, SBI and RRB don't keep a permanent official archive (SSC and RRB papers come with the answer keys for a
    short time only), so those exams show the pattern history but no papers. We never link to unofficial copies.
- **✍ Log my score** next to each paper: opens Mock Tests with the form already filled in (paper name, your exam,
  total marks and questions from the pattern). Solve the paper, then just enter your score.
- Library files: `pattern_history` (year, title, details, source_url) and `past_papers` (year, stage, paper, title, url).
  A paper's stage and paper must exist in the exam's pattern, or the server won't start (tests check this).
- Check: open the library → UPSC CSE → see the timeline and the 2026 papers. Click "Open paper" (the PDF opens), then
  "Log my score": Mock Tests opens with "UPSC CSE Prelims 2026: General Studies Paper I", 200 marks and 100 questions filled in.

## 20. What to study next (Dashboard)
- A new **🧭 What to study next** card at the top of the Dashboard: up to 5 topics, each with the reason it was picked.
  Click one to open its exam (or the revision planner for revisions).
- Picked from your own data, most urgent first; a topic is never listed twice:
  1. **🔁 Revisions** overdue or due today (at most 2): "Revision overdue by 4 days".
  2. **📉 Weakest mock-test subject**: from your last 5 mock tests with marks per subject, the subject averaging under 50%.
     It suggests the topic to work on there: one you're in the middle of, else a High-priority one, else the next in order.
     "Economy averaged 40% in your last 2 mock tests".
  3. **⏸ Stuck topics**: "in progress" but not touched for more than 7 days.
  4. **🔴 High priority, not started** in your nearest exam (by exam date): "High priority, not started · exam in 45 days".
     Library suggestions count, so a freshly added library exam gets suggestions at once.
- Worked out each time you open the Dashboard (still one request); nothing extra is stored.
- Check: add SSC CGL from the library with a date, open the Dashboard: High-priority topics appear. Log a mock test with
  marks per subject where one subject is below 50%: that subject's topic appears with the reason.

## 21. Readiness score
- One number out of 100 per exam, with a label: **Early days** (under 40), **Getting there** (40-69), **On track** (70+).
  Shown as a badge on each exam (Syllabus page and the Dashboard), and in full on the exam's own page.
- Made of three parts, each shown with its own bar so the score is never a mystery:
  - **Syllabus done (50%)**: done topics weighted by priority: High counts 3, Medium (or no tag) 2, Low 1.
    So finishing High topics moves the score most.
  - **Revisions on time (20%)**: of your done topics, the share whose revision isn't overdue (due today is fine).
  - **Mock test average (30%)**: your latest 5 mock tests linked to that exam (negative scores count as 0).
- A part with no data yet (no done topics, or no mock tests for the exam) is **left out** and the others count more;
  the page says what to do to add it. An exam with no topics has no score.
- Changing a topic's status or priority updates the score on the exam page straight away.
- Worked out on request (one extra request on the Syllabus page; inside the Dashboard's single request). Nothing stored.
- Check: open an exam, mark a High topic done and see "Syllabus done" jump more than for a Low one. Log a mock test
  for that exam: "Mock test average" appears and the score changes.

## 22. "Syllabus updated" notice for library exams
- When a library exam's syllabus gets a new version, everyone who added it earlier sees **📢 Syllabus updated** on the
  exam card, and on the exam's page a panel: **"The official syllabus has changed"** with the reason (from the notice).
- It lists only what affects **your** copy, with a tick box per change:
  - **New topics** (ticked): topics you don't have yet; a whole new subject is created if needed.
  - **Renamed** (ticked): the topic is renamed in place, so its progress, revisions and notes stay.
  - **Dropped** (not ticked): topics no longer in the official syllabus that you still have. Removing works like
    deleting by hand (notes are kept, just unlinked), with a warning on topics you've already studied.
  - A topic you already added by hand, or already deleted, isn't listed again.
- **Apply ticked changes**, or **Keep my syllabus as it is**. Either way the notice goes away (your copy is now
  "up to date"). Nothing ever changes without you clicking.
- Several versions behind? The changes are combined (e.g. added in v2 and removed in v3 = nothing to do).
- For whoever updates a library file: raise `version`, and add a `changelog` entry saying what changed (the server
  refuses to start without one, so users never see an unexplained notice). Use `renamed` for renames.
- Right now every library exam is still version 1 (no syllabus has changed since they were written), so no one sees
  the notice yet.
- Check (locally, then undo it): in `backend/app/catalog/ssc-gd.json` set `"version": 2`, add the topic `"Test topic"`
  to the first subject's `topics`, and add
  `"changelog": [{"version": 2, "date": "2026-12-12", "summary": "Test change.", "added": [{"subject": "<first subject's name>", "topic": "Test topic"}]}]`.
  Restart the backend: your SSC GD exam shows "📢 Syllabus updated"; apply it and "Test topic" appears at the end of the
  subject. Then `git checkout backend/app/catalog/ssc-gd.json`.

## 23. Study links for Reasoning, English and Computer topics
- **430 new free study links** on topics that had none, shown with the same green **📗** chip (your exam) and under
  each topic in the library. Only official, free sources:
  - **IGNOU eGyanKosh** (egyankosh.ac.in): university course units on grammar, vocabulary, comprehension, précis,
    essay and letter writing, logic (syllogisms, inferences, fallacies), critical thinking, decision making, and
    computer basics, MS Office, internet, e-banking.
  - **NIOS** (nios.ac.in): Data Entry Operations and Computer Science lessons, English lessons, a reasoning lesson.
  - **NCERT** (ncert.nic.in): Computer Science / Informatics Practices chapters, and maths chapters for series,
    patterns, Venn diagrams, symmetry (mirror images, paper folding) and data.
  - **NPTEL** (nptel.ac.in): the IIT Madras course "English Language for Competitive Exams" (for fillers and sentence
    improvement only).
  - **CBSE** (cbseacademic.nic.in): the Cyber Safety handbook, for the cyber security topics.
- Every link was opened and its unit or chapter title read from the PDF before adding it; at most 3 links per topic.
- Coverage:
  - **Computer**: every topic (SSC CGL, CHSL, SBI PO).
  - **English**: every topic in SSC, CDS, NDA and SBI; 11 of 12 in IBPS; most essay / descriptive topics.
  - **Reasoning**: partly, about a third to a half of the topics per exam (series, Venn diagrams, syllogisms,
    statements and conclusions, mirror images, directions, decision making). Exam-style topics such as coding-decoding,
    blood relations, seating arrangement and puzzles have no official free material, so they have no links.
- Some material uses old software versions (NIOS teaches Office 2007); the ideas are the same.
- Check: open your SSC CGL exam → Computer Knowledge → a topic like "MS Excel" shows **📗 3**; click it and open a PDF.

## 24. Past papers inside Mock Tests and PYQs (official links only)
Before, the Mock Tests and PYQ pages only let you type data. Now they work from the official papers.
- **Mock Tests** opens with your exams as cards (official papers, tests logged, last score). Click an exam to see its papers by year: **Open paper ↗**, **Log my score** (form pre-filled, the paper then shows "✓ 112/200"), your trend and list, and "+ Add a test taken elsewhere".
- **PYQs** has "Previous year papers" on top (pick an exam, open a paper, **Note a question**). "My question notebook" is lighter: the question text is optional if you give the question number; the paper link is attached.
- Mock tests and PYQs get an optional `paper_url`, checked against the exam library (official papers only, and it must belong to the same exam).
- Exams without official papers (SSC, RRB, IBPS, SBI) show an honest message with the exam body's official site, and manual logging still works. Private coaching sites (e.g. Adda247) are NOT used: their terms forbid copying.
- New endpoints: `GET /api/mock-tests/exams`, `GET /api/exams/{id}/papers`.

Check:
1. Mock Tests shows your exams as cards; click UPSC to see the papers by year.
2. Click "Log my score" on a paper, save: the paper now shows "✓ score".
3. PYQs: pick UPSC, "Note a question" on a paper, enter only a question number, save; the card shows "Q45" and "Open paper ↗".
4. Open an SSC exam: you see the official-site message, not a list of papers.
