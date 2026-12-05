import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import './utils/theme' // keeps light / dark mode in step with the device
import './utils/install' // starts listening for the browser's "can install" signal straight away

// Install as an app (PWA): register the service worker in the built app only (not while developing,
// where it would keep serving old files).
if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => {
      // Not supported or blocked: the app still works, just without offline start.
    })
  })
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
