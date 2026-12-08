// Runs BEFORE the page is drawn (it is loaded in <head>), so dark mode never flashes white first.
// The choice is saved by src/utils/theme.js: "system" (follow the phone / computer), "light" or "dark".
;(function () {
  try {
    var choice = localStorage.getItem('studyroom_theme') || 'system'
    var dark = choice === 'dark' || (choice === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches)
    if (dark) document.documentElement.classList.add('dark')
  } catch {
    // storage blocked: stay light
  }
})()
