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
