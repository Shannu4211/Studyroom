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
  the PDF itself. Reasoning, English and Computer topics have none (NCERT doesn't cover them).
- Check: open the library, filter "SSC", open SSC CGL, look through the pattern and syllabus, add it with a date,
  mark a topic done, and see the progress on Syllabus. Back in the library the card says "✓ In your exams".
