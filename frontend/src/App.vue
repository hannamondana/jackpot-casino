<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import TopBar from '@/components/TopBar.vue'
import BottomNav from '@/components/BottomNav.vue'
import { useUserStore } from '@/stores/user'
import { initTelegram } from '@/lib/auth'
import { useSound } from '@/lib/sound'

const user = useUserStore()
const { playClick } = useSound()

// Реактивная переменная для проверки
const hasInitData = ref(false)
const isDev = !import.meta.env.DEV

function checkTelegramData() {
  const tg = window.Telegram?.WebApp;
  
  // 1. Если данные есть стандартно
  if (tg && tg.initData) {
    hasInitData.value = true;
    return;
  }

  // 2. Костыль для NetGram: данные в URL
  const urlParams = new URLSearchParams(window.location.search);
  const tgData = urlParams.get('tgWebAppData');
  
  if (tgData) {
    hasInitData.value = true;
    if (tg) {
      // Подсовываем данные, чтобы остальные модули видели их
      Object.defineProperty(tg, 'initData', { value: tgData, writable: false });
      const unsafe = {};
      new URLSearchParams(tgData).forEach((val, key) => {
        if (key === 'user') {
          try { unsafe[key] = JSON.parse(val); } catch(e) { unsafe[key] = val; }
        } else {
          unsafe[key] = val;
        }
      });
      Object.defineProperty(tg, 'initDataUnsafe', { value: unsafe, writable: false });
    }
  } else {
    hasInitData.value = false;
  }
}

// Проверяем доступ (если не в dev и нет данных — показываем заглушку)
const externalAccess = computed(() => isDev && !hasInitData.value)

function onPointerDown(event) {
  const target = event.target
  if (!(target instanceof Element)) return
  if (target.closest('button, .nav-item, a')) playClick()
}

async function bootstrap() {
  if (externalAccess.value) return
  initTelegram()
  try {
    await user.fetchMe()
  } catch {
    /* banner below exposes retry */
  }
}

onMounted(() => {
  document.addEventListener('pointerdown', onPointerDown, { passive: true })
  
  // Даем SDK 200мс на инициализацию, потом проверяем данные
  setTimeout(() => {
    checkTelegramData();
    bootstrap();
  }, 200)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onPointerDown)
})
</script>

<template>
  <div v-if="externalAccess" class="telegram-gate">
    <div class="gate-card">
      <span class="gate-mark" aria-hidden="true">TG</span>
      <h1>Только в Telegram</h1>
      <p>JACKPOT CASINO открывается внутри Telegram Mini App. Запустите бота и нажмите «🎮 Открыть казино».</p>
      <small>Прямой вход через браузер закрыт.</small>
    </div>
  </div>

  <div v-else class="app-frame">
    <TopBar />
    <div v-if="user.error && !user.loaded" class="api-banner">
      <span>API недоступен: {{ user.error }}</span>
      <button type="button" @click="bootstrap">Повторить</button>
    </div>
    <div v-if="user.isBanned" class="ban-banner">Аккаунт заблокирован. Игры и пополнение недоступны.</div>
    <main>
      <router-view v-slot="{ Component }">
        <transition name="view" mode="out-in">
          <component :is="Component" />
        </transition>
      </router-view>
    </main>
    <BottomNav />
  </div>
</template>

<style>
.view-enter-active,
.view-leave-active {
  transition: opacity 0.18s ease, transform 0.18s ease;
}
.view-enter-from {
  opacity: 0;
  transform: translateY(6px);
}
.view-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
.api-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin: 0 16px 8px;
  padding: 8px 10px;
  border-radius: 10px;
  border: 1px solid rgba(255, 77, 94, 0.35);
  background: rgba(255, 77, 94, 0.1);
  font-size: 10px;
  color: #ffb9be;
}
.api-banner button {
  padding: 4px 8px;
  border-radius: 7px;
  background: rgba(255, 255, 255, 0.08);
  font-size: 9px;
  font-weight: 700;
  color: #fff;
}
.ban-banner {
  margin: 0 16px 8px;
  padding: 9px 11px;
  border-radius: 10px;
  border: 1px solid rgba(255, 77, 94, 0.4);
  background: rgba(255, 77, 94, 0.12);
  font-size: 11px;
  font-weight: 600;
  color: #ffc1c5;
}
.telegram-gate {
  display: grid;
  place-items: center;
  min-height: 100dvh;
  padding: 24px;
}
.gate-card {
  width: 100%;
  max-width: 360px;
  padding: 26px 20px;
  border-radius: 24px;
  border: 1px solid rgba(255, 207, 90, 0.18);
  background:
    radial-gradient(90% 70% at 50% -10%, rgba(255, 170, 30, 0.16), transparent 62%),
    linear-gradient(180deg, #1e1508, #0a0603);
  text-align: center;
}
.gate-mark {
  display: grid;
  place-items: center;
  width: 56px;
  height: 56px;
  margin: 0 auto 14px;
  border-radius: 16px;
  background: linear-gradient(160deg, #2ea9e8, #1d6fa5);
  box-shadow: 0 8px 24px rgba(46, 169, 232, 0.3);
  font-size: 18px;
  font-weight: 800;
  color: #fff;
}
.gate-card h1 {
  font-size: 22px;
  font-weight: 700;
  color: var(--gold-100);
}
.gate-card p {
  margin-top: 10px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--ink-300);
}
.gate-card small {
  display: block;
  margin-top: 14px;
  font-size: 9px;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--ink-500);
}
</style>
