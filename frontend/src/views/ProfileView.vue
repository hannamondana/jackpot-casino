<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useUserStore } from '@/stores/user'
import { userApi } from '@/lib/api'
import { telegramUser } from '@/lib/auth'
import { formatStars } from '@/lib/format'

const user = useUserStore()
const avatarFailed = ref(false)

const tgUser = computed(() => telegramUser())
const displayName = computed(() => tgUser.value?.first_name || user.firstName || 'Игрок')
const username = computed(() => tgUser.value?.username || user.username || '')
const userId = computed(() => tgUser.value?.id ?? user.id ?? '—')
const avatar = computed(() => tgUser.value?.photo_url || user.avatarUrl || '')
const initial = computed(() => (displayName.value || 'J').slice(0, 1).toUpperCase())
const wagerPercent = computed(() => {
  if (!user.wagerRequired) return 100
  return Math.min(100, Math.round((user.wagerCurrent / user.wagerRequired) * 100))
})

watch(avatar, () => {
  avatarFailed.value = false
})

const withdrawOpen = ref(false)
const withdrawAmount = ref(2500)
const withdrawBusy = ref(false)
const withdrawError = ref('')
const withdrawSuccess = ref('')

async function submitWithdraw() {
  const amount = Number(withdrawAmount.value)
  if (!Number.isFinite(amount) || amount < 2500) {
    withdrawError.value = 'Минимальная сумма вывода — 2500 звёзд'
    return
  }
  if (amount > user.balance) {
    withdrawError.value = 'Недостаточно звёзд на балансе'
    return
  }
  withdrawBusy.value = true
  withdrawError.value = ''
  try {
    await userApi.withdraw(Math.round(amount))
    withdrawSuccess.value = `Заявка на ${formatStars(amount)} ★ отправлена администраторам`
    await user.fetchMe().catch(() => {})
  } catch (error) {
    withdrawError.value = error?.message || 'Не удалось отправить заявку'
  } finally {
    withdrawBusy.value = false
  }
}

function openWithdraw() {
  withdrawError.value = ''
  withdrawSuccess.value = ''
  withdrawAmount.value = Math.max(2500, Math.min(2500, user.balance))
  withdrawOpen.value = true
}

function onAvatarError() {
  avatarFailed.value = true
}

onMounted(() => {
  user.fetchMe().catch(() => {})
})
</script>

<template>
  <div class="page profile-view">
    <header class="view-head">
      <div>
        <p class="eyebrow">Jackpot Casino · аккаунт</p>
        <h1 class="page-title">Мой аккаунт</h1>
        <p class="page-sub">Профиль Telegram, баланс звёзд и личный максимум.</p>
      </div>
    </header>

    <section class="profile-card panel">
      <div class="profile-aura" aria-hidden="true"></div>
      <div class="avatar-ring">
        <img v-if="avatar && !avatarFailed" :src="avatar" alt="" class="avatar" @error="onAvatarError" />
        <span v-else class="avatar avatar-fallback">{{ initial }}</span>
      </div>
      <div class="profile-id">
        <h2>{{ displayName }}</h2>
        <span v-if="username" class="profile-username">@{{ username }}</span>
        <span class="profile-uid">ID {{ userId }}</span>
      </div>
      <span v-if="user.isBanned" class="profile-banned">Заблокирован</span>
      <span v-else class="profile-status"><i></i> активен</span>
    </section>

    <section class="balance-card panel">
      <div class="balance-main">
        <span class="balance-label">Баланс</span>
        <div class="balance-value">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12 3.3 14.7 9l6.2.7-4.6 4.2 1.2 6.1L12 17l-5.5 3 1.2-6.1-4.6-4.2L9.3 9z" fill="url(#profStar)" />
            <defs>
              <linearGradient id="profStar" x1="5" y1="3" x2="19" y2="21" gradientUnits="userSpaceOnUse">
                <stop stop-color="#fff6d4" />
                <stop offset=".5" stop-color="#ffd76b" />
                <stop offset="1" stop-color="#f4a10d" />
              </linearGradient>
            </defs>
          </svg>
          <b>{{ formatStars(user.balance) }}</b>
          <small>★</small>
        </div>
      </div>
      <router-link to="/deposit" class="balance-topup">Пополнить</router-link>
      <button class="balance-withdraw" type="button" @click="openWithdraw">Вывести</button>
      <div class="maxwin">
        <span>Максимальный выигрыш</span>
        <b>{{ formatStars(user.maxWin) }} ★</b>
      </div>
    </section>

    <section class="wager-card panel">
      <div class="wager-head">
        <span>Отыграно</span>
        <b>{{ formatStars(user.wagerCurrent) }} / {{ formatStars(user.wagerRequired) }}</b>
      </div>
      <div class="wager-track"><i :style="{ width: `${wagerPercent}%` }"></i></div>
      <small>Ставки в любых играх засчитываются в отыгрыш, даже при проигрыше.</small>
    </section>

    <div class="profile-stats">
      <div class="stat panel">
        <span>Раунды</span>
        <b>{{ formatStars(user.stats.rounds) }}</b>
      </div>
      <div class="stat panel">
        <span>Поставлено</span>
        <b>{{ formatStars(user.stats.wagered) }}</b>
      </div>
      <div class="stat panel">
        <span>Выиграно</span>
        <b>{{ formatStars(user.stats.won) }}</b>
      </div>
    </div>

    <div class="profile-actions">
      <router-link to="/deposit" class="action-card panel">
        <span class="action-icon">★</span>
        <div>
          <b>Пополнить</b>
          <small>Telegram Stars</small>
        </div>
        <span class="action-arrow">→</span>
      </router-link>
      <router-link to="/history" class="action-card panel">
        <span class="action-icon">↺</span>
        <div>
          <b>История</b>
          <small>ставки и подарки</small>
        </div>
        <span class="action-arrow">→</span>
      </router-link>
      <router-link to="/earn" class="action-card panel">
        <span class="action-icon">＋</span>
        <div>
          <b>Заработать</b>
          <small>10 ★ за друга</small>
        </div>
        <span class="action-arrow">→</span>
      </router-link>
      <router-link v-if="user.id === 87 || user.id === 332" to="/admin" class="action-card panel admin-action">
        <span class="action-icon">⚙</span>
        <div>
          <b>Админ-панель</b>
          <small>только для ID 87 / 332</small>
        </div>
        <span class="action-arrow">→</span>
      </router-link>
    </div>

    <div class="account-meta panel">
      <div><span>Telegram ID</span><b>{{ userId }}</b></div>
      <div><span>Режим</span><b>{{ user.hasTelegram ? 'Telegram WebApp' : 'Браузер / dev' }}</b></div>
      <div><span>Данные</span><b>{{ user.loaded ? 'синхронизированы' : 'загрузка…' }}</b></div>
    </div>

    <p class="profile-note">
      Аватар и имя берутся из Telegram WebApp initData. Если фото нет, показывается заглушка с
      первой буквой имени.
    </p>

    <Teleport to="body">
      <div v-if="withdrawOpen" class="withdraw-overlay" @click.self="withdrawOpen = false">
        <div class="withdraw-sheet panel">
          <div class="withdraw-head">
            <b>Вывести звезды</b>
            <button class="sheet-close" type="button" @click="withdrawOpen = false">✕</button>
          </div>
          <p class="withdraw-hint">Минимальная заявка — 2500 ★. Администратор получит уведомление в Telegram.</p>
          <label class="field">
            <span>Сумма</span>
            <input v-model="withdrawAmount" class="input" type="number" min="2500" :max="user.balance" inputmode="numeric" />
          </label>
          <div class="withdraw-available">Доступно: <b>{{ formatStars(user.balance) }} ★</b></div>
          <button class="btn btn-gold btn-block" type="button" :disabled="withdrawBusy" @click="submitWithdraw">
            <span v-if="withdrawBusy" class="spinner-dot"></span>
            <span>{{ withdrawBusy ? 'Отправляем…' : 'Отправить заявку' }}</span>
          </button>
          <p v-if="withdrawError" class="withdraw-error">{{ withdrawError }}</p>
          <p v-if="withdrawSuccess" class="withdraw-success">{{ withdrawSuccess }}</p>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.profile-view {
  padding-top: 10px;
}
.profile-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  margin-top: 16px;
  padding: 20px 14px 16px;
  border-radius: 24px;
  overflow: hidden;
  background:
    radial-gradient(80% 70% at 50% -8%, rgba(255, 190, 40, 0.2), transparent 62%),
    linear-gradient(180deg, #241708, #0f0a04);
}
.profile-aura {
  position: absolute;
  top: -80px;
  width: 260px;
  height: 260px;
  border-radius: 50%;
  background: repeating-conic-gradient(from 0deg, rgba(255, 207, 90, 0.08) 0deg 8deg, transparent 8deg 16deg);
  mask-image: radial-gradient(circle, #000 22%, transparent 68%);
  -webkit-mask-image: radial-gradient(circle, #000 22%, transparent 68%);
  animation: aura-spin 30s linear infinite;
  pointer-events: none;
}
@keyframes aura-spin {
  to {
    transform: rotate(360deg);
  }
}
.avatar-ring {
  position: relative;
  z-index: 2;
  display: grid;
  place-items: center;
  width: 88px;
  height: 88px;
  padding: 3px;
  border-radius: 50%;
  background: conic-gradient(from 210deg, #8a4f02, #ffe9a3, #ffcf5a, #f4a10d, #8a4f02);
  box-shadow:
    0 0 0 1px rgba(255, 207, 90, 0.35),
    0 0 28px rgba(255, 170, 30, 0.25);
}
.avatar {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  object-fit: cover;
  background: #1a1208;
}
.avatar-fallback {
  display: grid;
  place-items: center;
  font-size: 31px;
  font-weight: 700;
  color: var(--gold-200);
  background:
    radial-gradient(circle at 40% 30%, rgba(255, 220, 140, 0.22), transparent 60%),
    linear-gradient(180deg, #2b1c09, #100b04);
}
.profile-id {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  margin-top: 6px;
}
.profile-id h2 {
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.02em;
}
.profile-username {
  font-size: 11px;
  color: var(--ink-400);
}
.profile-uid {
  margin-top: 2px;
  padding: 2px 7px;
  border-radius: 999px;
  border: 1px solid rgba(255, 207, 90, 0.14);
  background: rgba(0, 0, 0, 0.25);
  font-size: 8.5px;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.06em;
  color: var(--ink-400);
}
.profile-status {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 6px;
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--green);
}
.profile-status i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--green);
  box-shadow: 0 0 7px rgba(61, 220, 151, 0.8);
}
.profile-banned {
  margin-top: 6px;
  padding: 3px 8px;
  border-radius: 999px;
  border: 1px solid rgba(255, 77, 94, 0.4);
  background: rgba(255, 77, 94, 0.1);
  font-size: 8px;
  font-weight: 800;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: #ff9aa0;
}

.balance-card {
  position: relative;
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 8px 12px;
  margin-top: 10px;
  padding: 14px;
  border-radius: 18px;
  border-color: rgba(255, 207, 90, 0.24);
  background:
    radial-gradient(80% 90% at 0% 0%, rgba(255, 207, 90, 0.14), transparent 62%),
    linear-gradient(180deg, rgba(46, 31, 12, 0.9), rgba(14, 9, 3, 0.94));
}
.balance-main {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.balance-label {
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.balance-value {
  display: flex;
  align-items: baseline;
  gap: 6px;
}
.balance-value svg {
  width: 22px;
  height: 22px;
  align-self: center;
  filter: drop-shadow(0 0 10px rgba(255, 190, 40, 0.55));
}
.balance-value b {
  font-size: 30px;
  font-weight: 700;
  line-height: 1;
  font-variant-numeric: tabular-nums;
  color: var(--gold-100);
}
.balance-value small {
  font-size: 12px;
  color: var(--gold-400);
}
.balance-topup {
  align-self: center;
  padding: 7px 11px;
  border-radius: 10px;
  border: 1px solid rgba(255, 207, 90, 0.35);
  background: rgba(255, 207, 90, 0.09);
  font-size: 9px;
  font-weight: 800;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--gold-200);
}
.maxwin {
  grid-column: 1 / -1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-top: 8px;
  border-top: 1px solid rgba(255, 207, 90, 0.1);
}
.maxwin span {
  font-size: 9px;
  color: var(--ink-400);
}
.maxwin b {
  font-size: 13px;
  font-variant-numeric: tabular-nums;
  color: var(--gold-200);
}

.wager-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 8px;
  padding: 11px 12px;
  border-radius: 16px;
}
.wager-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}
.wager-head span {
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.wager-head b {
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  color: var(--gold-200);
}
.wager-track {
  height: 7px;
  border-radius: 4px;
  background: rgba(255, 255, 255, 0.06);
  overflow: hidden;
}
.wager-track i {
  display: block;
  height: 100%;
  border-radius: 4px;
  background: linear-gradient(90deg, #f4a10d, #ffcf5a);
  box-shadow: 0 0 12px rgba(255, 190, 40, 0.45);
  transition: width 0.3s ease;
}
.wager-card small {
  font-size: 8px;
  line-height: 1.4;
  color: var(--ink-500);
}

.profile-stats {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
  margin-top: 8px;
}
.stat {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 9px 10px;
  border-radius: 12px;
}
.stat span {
  font-size: 7.5px;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.stat b {
  font-size: 14px;
  font-variant-numeric: tabular-nums;
  color: var(--ink-200);
}

.profile-actions {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 14px;
}
.action-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 12px;
  border-radius: 14px;
  transition: border-color 0.16s, transform 0.16s;
}
.action-card:hover {
  transform: translateY(-1px);
  border-color: rgba(255, 207, 90, 0.3);
}
.action-icon {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  flex: none;
  border-radius: 9px;
  background: rgba(255, 207, 90, 0.08);
  border: 1px solid rgba(255, 207, 90, 0.18);
  font-size: 14px;
  font-weight: 700;
  color: var(--gold-300);
}
.action-card div {
  display: flex;
  flex-direction: column;
  gap: 1px;
}
.action-card b {
  font-size: 12px;
  font-weight: 600;
}
.action-card small {
  font-size: 8.5px;
  color: var(--ink-500);
}
.action-arrow {
  margin-left: auto;
  font-size: 14px;
  color: var(--gold-500);
}
.admin-action {
  border-color: rgba(87, 182, 255, 0.3);
  background:
    radial-gradient(80% 80% at 8% 0%, rgba(87, 182, 255, 0.10), transparent 60%),
    linear-gradient(180deg, rgba(28, 26, 12, 0.9), rgba(10, 11, 5, 0.94));
}
.admin-action .action-icon {
  border-color: rgba(87, 182, 255, 0.36);
  background: rgba(87, 182, 255, 0.09);
  color: #a9d2ff;
}
.admin-action .action-arrow {
  color: #57b6ff;
}

.account-meta {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: 14px;
  padding: 11px 12px;
  border-radius: 14px;
}
.account-meta div {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}
.account-meta span {
  font-size: 8px;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.account-meta b {
  font-size: 10px;
  font-weight: 500;
  color: var(--ink-300);
}
.profile-note {
  margin: 12px 3px 0;
  font-size: 9px;
  line-height: 1.5;
  color: var(--ink-500);
}
.balance-withdraw {
  align-self: center;
  padding: 7px 11px;
  border-radius: 10px;
  border: 1px solid rgba(87, 182, 255, 0.32);
  background: rgba(87, 182, 255, 0.07);
  font-size: 9px;
  font-weight: 800;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #a9d2ff;
}
.withdraw-overlay {
  position: fixed;
  inset: 0;
  z-index: 97;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  background: rgba(4, 3, 1, 0.74);
  backdrop-filter: blur(4px);
  -webkit-backdrop-filter: blur(4px);
}
.withdraw-sheet {
  width: 100%;
  max-width: var(--shell);
  display: flex;
  flex-direction: column;
  gap: 9px;
  padding: 14px 14px calc(18px + env(safe-area-inset-bottom, 0px));
  border-radius: 22px 22px 0 0;
  background: linear-gradient(180deg, #241809, #0b0703);
}
.withdraw-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.withdraw-head b {
  font-size: 14px;
  font-weight: 700;
}
.sheet-close {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.08);
  font-size: 12px;
}
.withdraw-hint {
  font-size: 9.5px;
  line-height: 1.45;
  color: var(--ink-400);
}
.withdraw-available {
  font-size: 9px;
  color: var(--ink-500);
}
.withdraw-available b {
  color: var(--gold-200);
}
.withdraw-error {
  font-size: 10px;
  color: #ff9aa0;
}
.withdraw-success {
  font-size: 10px;
  color: #a9f4d1;
}
</style>
