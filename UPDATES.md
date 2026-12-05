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
