// Sounds made in the browser (Web Audio API). No audio files, so nothing can break or need a licence.
// Browsers only allow sound after the user clicked or tapped something,
// so call unlockAudio() from a button handler (the Start button does this).

let audioContext = null

export function unlockAudio() {
  try {
    if (!audioContext) {
      const AudioContextClass = window.AudioContext || window.webkitAudioContext
      if (!AudioContextClass) return null
      audioContext = new AudioContextClass()
    }
    if (audioContext.state === 'suspended') audioContext.resume()
    return audioContext
  } catch {
    return null
  }
}

// Three short beeps: a phase has ended.
export function playBeep() {
  const ctx = unlockAudio()
  if (!ctx) return
  const start = ctx.currentTime
  for (let i = 0; i < 3; i++) {
    const at = start + i * 0.28
    const oscillator = ctx.createOscillator()
    const gain = ctx.createGain()
    oscillator.type = 'sine'
    oscillator.frequency.value = 880
    // Fade in and out quickly, so it doesn't click.
    gain.gain.setValueAtTime(0, at)
    gain.gain.linearRampToValueAtTime(0.25, at + 0.02)
    gain.gain.linearRampToValueAtTime(0, at + 0.2)
    oscillator.connect(gain)
    gain.connect(ctx.destination)
    oscillator.start(at)
    oscillator.stop(at + 0.22)
  }
}

// ----- Ambient sound: looping noise -----
// white = bright hiss, brown = deep rumble, rain = hiss without the very low and very high parts.
const LEVEL = { rain: 0.6, brown: 1, white: 0.35 } // each noise has a different loudness, so we even them out
let ambient = null // { source, gain, type }

function makeNoise(ctx, brown) {
  const buffer = ctx.createBuffer(1, ctx.sampleRate * 4, ctx.sampleRate) // 4 seconds, played in a loop
  const data = buffer.getChannelData(0)
  let last = 0
  for (let i = 0; i < data.length; i++) {
    const white = Math.random() * 2 - 1
    if (brown) {
      last = (last + 0.02 * white) / 1.02 // slowly drifting random walk = deep rumble
      data[i] = last * 3.5
    } else {
      data[i] = white
    }
  }
  return buffer
}

export function stopAmbient() {
  if (!ambient) return
  try {
    ambient.source.stop()
    ambient.source.disconnect()
  } catch {
    // already stopped
  }
  ambient = null
}

// type: 'rain' | 'brown' | 'white'. volume: 0 to 1.
export function startAmbient(type, volume) {
  stopAmbient()
  const ctx = unlockAudio()
  if (!ctx || !LEVEL[type]) return

  const source = ctx.createBufferSource()
  source.buffer = makeNoise(ctx, type === 'brown')
  source.loop = true

  const gain = ctx.createGain()
  gain.gain.value = volume * LEVEL[type]

  if (type === 'rain') {
    const highpass = ctx.createBiquadFilter()
    highpass.type = 'highpass'
    highpass.frequency.value = 700
    const lowpass = ctx.createBiquadFilter()
    lowpass.type = 'lowpass'
    lowpass.frequency.value = 7000
    source.connect(highpass)
    highpass.connect(lowpass)
    lowpass.connect(gain)
  } else {
    source.connect(gain)
  }
  gain.connect(ctx.destination)
  source.start()
  ambient = { source, gain, type }
}

export function setAmbientVolume(volume) {
  if (ambient) ambient.gain.gain.value = volume * LEVEL[ambient.type]
}

// ----- Browser notifications (optional) -----
export function notificationsSupported() {
  return typeof window !== 'undefined' && 'Notification' in window
}

export function notificationPermission() {
  return notificationsSupported() ? Notification.permission : 'unsupported'
}

export async function requestNotifications() {
  if (!notificationsSupported()) return 'unsupported'
  try {
    return await Notification.requestPermission()
  } catch {
    return 'denied'
  }
}

export function showNotification(title, body) {
  if (!notificationsSupported() || Notification.permission !== 'granted') return
  try {
    new Notification(title, { body, tag: 'studyroom-timer' })
  } catch {
    // Some phone browsers don't allow this without a service worker. The beep still works.
  }
}
