<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useUserStore } from '@/stores/user'
import { formatStars } from '@/lib/format'
import { useSound } from '@/lib/sound'

const user = useUserStore()
const sound = useSound()

const soundOn = computed(() => sound.state.ambienceReady)
const avatar = computed(() => user.avatarUrl)
const initial = computed(() => user.initials)
const isFullscreen = ref(false)

function syncFullscreen() {
  isFullscreen.value = Boolean(document.fullscreenElement)
}

function toggleFullscreen() {
  if (document.fullscreenElement) {
    document.exitFullscreen?.()
  } else {
    document.documentElement.requestFullscreen?.().catch(() => {})
  }
}

onMounted(() => {
  document.addEventListener('fullscreenchange', syncFullscreen)
  syncFullscreen()
})
onBeforeUnmount(() => document.removeEventListener('fullscreenchange', syncFullscreen))
</script>

<template>
  <header class="topbar">
    <router-link to="/" class="brand" aria-label="Jackpot Casino — на главную">
      <span class="brand-mark" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="none">
          <path
            d="M12 3.2 14.6 9l6.3.7-4.7 4.2 1.3 6.2L12 17.1 6.5 20.1l1.3-6.2L3.1 9.7 9.4 9z"
            fill="url(#brandStar)"
          />
          <defs>
            <linearGradient id="brandStar" x1="4" y1="3" x2="20" y2="21" gradientUnits="userSpaceOnUse">
              <stop stop-color="#fff6d4" />
              <stop offset=".45" stop-color="#ffd76b" />
              <stop offset="1" stop-color="#e08f00" />
            </linearGradient>
          </defs>
        </svg>
      </span>
      <span class="brand-word">
        Jackpot Casino
        <small>play the gold</small>
      </span>
    </router-link>

    <div class="top-actions">
      <router-link to="/deposit" class="balance" :title="`Баланс: ${formatStars(user.balance)} звёзд`">
        <svg class="balance-star" viewBox="0 0 24 24" aria-hidden="true">
          <path
            d="M12 3.3 14.7 9l6.2.7-4.6 4.2 1.2 6.1L12 17l-5.5 3 1.2-6.1-4.6-4.2L9.3 9z"
            fill="url(#balanceStar)"
          />
          <defs>
            <linearGradient id="balanceStar" x1="5" y1="3" x2="19" y2="21" gradientUnits="userSpaceOnUse">
              <stop stop-color="#fff6d4" />
              <stop offset=".5" stop-color="#ffd76b" />
              <stop offset="1" stop-color="#f4a10d" />
            </linearGradient>
          </defs>
        </svg>
        <span>{{ formatStars(user.balance) }}</span>
      </router-link>

      <router-link to="/profile" class="avatar-btn" aria-label="Мой аккаунт">
        <img v-if="avatar" :src="avatar" alt="" class="avatar-img" />
        <span v-else class="avatar-fallback">{{ initial }}</span>
      </router-link>

      <button
        class="icon-btn"
        type="button"
        :aria-label="isFullscreen ? 'Выйти из полноэкранного режима' : 'Полноэкранный режим'"
        :title="isFullscreen ? 'Выйти из полноэкранного режима' : 'Полноэкранный режим'"
        @click="toggleFullscreen"
      >
        <svg v-if="isFullscreen" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5" />
        </svg>
        <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" />
        </svg>
      </button>

      <button
        class="icon-btn"
        type="button"
        :aria-label="soundOn ? 'Выключить музыку' : 'Включить музыку'"
        :title="soundOn ? 'Выключить музыку' : 'Включить музыку'"
        @click="sound.toggleAmbient"
      >
        <svg v-if="soundOn" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <path d="M11 5 6 9H3v6h3l5 4zM15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13" />
        </svg>
        <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <path d="M11 5 6 9H3v6h3l5 4zM16 9l5 6M21 9l-5 6" />
        </svg>
      </button>
    </div>
  </header>
</template>

<style scoped>
.top-actions {
  display: flex;
  align-items: center;
  gap: 6px;
}
.balance {
  max-width: 118px;
  overflow: hidden;
}
.balance span:last-child {
  overflow: hidden;
  text-overflow: ellipsis;
}
.balance-star {
  width: 15px;
  height: 15px;
  flex: none;
  filter: drop-shadow(0 0 5px rgba(255, 190, 40, 0.55));
}
.avatar-btn {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  flex: none;
  border-radius: 50%;
  overflow: hidden;
  border: 1px solid rgba(255, 207, 90, 0.32);
  background: linear-gradient(160deg, #35240c, #120b04);
  box-shadow: 0 0 10px rgba(255, 170, 30, 0.12);
}
.avatar-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.avatar-fallback {
  font-size: 12px;
  font-weight: 700;
  color: var(--gold-200);
}
@media (max-width: 380px) {
  .brand-word {
    font-size: 13px;
    letter-spacing: 0.1em;
  }
  .brand-word small {
    display: none;
  }
  .balance {
    max-width: 88px;
    padding: 0 8px 0 6px;
    font-size: 12px;
  }
  .icon-btn {
    display: none;
  }
}
</style>
