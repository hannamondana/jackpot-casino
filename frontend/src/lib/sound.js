import { reactive } from 'vue'

const STORAGE_MUTED = 'jackpotcasino.muted'

const state = reactive({
  muted: (() => {
    try {
      return localStorage.getItem(STORAGE_MUTED) === '1'
    } catch {
      return false
    }
  })(),
  ambienceReady: false,
})

let clickAudio = null
let ambientAudio = null

function haptic(style = 'light') {
  try {
    window?.Telegram?.WebApp?.HapticFeedback?.impactOccurred?.(style)
  } catch {
    /* haptics unavailable */
  }
}

function baseUrl() {
  return import.meta.env.BASE_URL || '/'
}

function ensureClick() {
  if (!clickAudio) {
    clickAudio = new Audio(`${baseUrl()}assets/3d/minecraft-click.mp3`)
    clickAudio.preload = 'auto'
    clickAudio.volume = 0.35
  }
  return clickAudio
}

function ensureAmbient() {
  if (!ambientAudio) {
    ambientAudio = new Audio(`${baseUrl()}assets/3d/background-sound.mp3`)
    ambientAudio.loop = true
    ambientAudio.volume = 0.22
  }
  return ambientAudio
}

export function useSound() {
  function playClick() {
    haptic('light')
    if (state.muted) return
    try {
      const audio = ensureClick()
      audio.currentTime = 0
      void audio.play().catch(() => {})
    } catch {
      /* audio unavailable */
    }
  }

  function playWin() {
    haptic('medium')
    if (state.muted) return
    try {
      const audio = ensureClick()
      audio.volume = 0.5
      audio.currentTime = 0
      void audio.play().catch(() => {})
      setTimeout(() => {
        audio.volume = 0.35
      }, 180)
    } catch {
      /* audio unavailable */
    }
  }

  function stopAmbient() {
    if (!ambientAudio) return
    ambientAudio.pause()
    state.ambienceReady = false
  }

  function toggleAmbient() {
    if (state.ambienceReady) {
      stopAmbient()
      return false
    }
    try {
      const audio = ensureAmbient()
      audio.volume = 0.22
      void audio
        .play()
        .then(() => {
          state.ambienceReady = true
        })
        .catch(() => {
          state.ambienceReady = false
        })
      return true
    } catch {
      return false
    }
  }

  function toggleMute() {
    state.muted = !state.muted
    try {
      localStorage.setItem(STORAGE_MUTED, state.muted ? '1' : '0')
    } catch {
      /* storage may be unavailable */
    }
    if (state.muted) stopAmbient()
    return state.muted
  }

  return { state, playClick, playWin, toggleAmbient, toggleMute }
}
