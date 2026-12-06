<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { useUserStore } from '@/stores/user'
import { formatStars } from '@/lib/format'

const user = useUserStore()
const copied = ref(false)
const copyError = ref('')
let resetTimer = null

const inviteLink = computed(
  () =>
    `https://t.me/jackpotbot/app?startapp=roulette_inviteCode${user.id ?? 0}_adSegmentCodefriends`,
)

async function copyLink() {
  copyError.value = ''
  try {
    await navigator.clipboard.writeText(inviteLink.value)
    copied.value = true
  } catch {
    try {
      const area = document.createElement('textarea')
      area.value = inviteLink.value
      area.setAttribute('readonly', '')
      area.style.position = 'fixed'
      area.style.opacity = '0'
      document.body.appendChild(area)
      area.select()
      const ok = document.execCommand('copy')
      document.body.removeChild(area)
      if (!ok) throw new Error('copy denied')
      copied.value = true
    } catch {
      copyError.value = 'Буфер обмена недоступен. Выделите ссылку вручную.'
    }
  }

  if (copied.value) {
    if (resetTimer) clearTimeout(resetTimer)
    resetTimer = setTimeout(() => {
      copied.value = false
    }, 2200)
  }
}

onBeforeUnmount(() => {
  if (resetTimer) clearTimeout(resetTimer)
})
</script>

<template>
  <div class="page earn-view">
    <header class="view-head">
      <div>
        <p class="eyebrow">Jackpot Casino · партнёрка</p>
        <h1 class="page-title">Заработать</h1>
        <p class="page-sub">Пригласите друга и вы получите 10 звезд.</p>
      </div>
      <div class="head-balance">
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path
            d="M12 3.3 14.7 9l6.2.7-4.6 4.2 1.2 6.1L12 17l-5.5 3 1.2-6.1-4.6-4.2L9.3 9z"
            fill="url(#earnStar)"
          />
          <defs>
            <linearGradient id="earnStar" x1="5" y1="3" x2="19" y2="21" gradientUnits="userSpaceOnUse">
              <stop stop-color="#fff6d4" />
              <stop offset=".5" stop-color="#ffd76b" />
              <stop offset="1" stop-color="#f4a10d" />
            </linearGradient>
          </defs>
        </svg>
        <b>{{ formatStars(user.balance) }}</b>
      </div>
    </header>

    <section class="earn-hero panel">
      <div class="earn-orbit" aria-hidden="true"></div>
      <div class="referral-mark" aria-hidden="true">
        <svg viewBox="0 0 64 64" fill="none">
          <circle cx="32" cy="32" r="25" stroke="url(#ring)" stroke-width="1.5" stroke-dasharray="3 5" />
          <path
            d="M32 17l4.6 10.2 11.1 1.2-8.3 7.5 2.2 10.9L32 41.2 22.4 46.8l2.2-10.9-8.3-7.5 11.1-1.2z"
            fill="url(#starFill)"
          />
          <defs>
            <linearGradient id="ring" x1="6" y1="6" x2="58" y2="58" gradientUnits="userSpaceOnUse">
              <stop stop-color="#ffe9a3" />
              <stop offset="1" stop-color="#f4a10d" stop-opacity=".2" />
            </linearGradient>
            <linearGradient id="starFill" x1="20" y1="16" x2="46" y2="48" gradientUnits="userSpaceOnUse">
              <stop stop-color="#fff6d4" />
              <stop offset=".5" stop-color="#ffd76b" />
              <stop offset="1" stop-color="#e08f00" />
            </linearGradient>
          </defs>
        </svg>
      </div>
      <span class="earn-badge">+10 ★ за друга</span>
      <h2 class="gold-text">Пригласите друга<br />и вы получите 10 звезд</h2>
      <p class="earn-sub">Друг открывает приложение по вашей ссылке — награда падает на баланс автоматически.</p>

      <div class="ref-box">
        <span class="ref-label">Ваша ссылка</span>
        <code>{{ inviteLink }}</code>
      </div>

      <button class="btn btn-gold btn-block" type="button" @click="copyLink">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" style="width: 15px; height: 15px">
          <rect x="9" y="9" width="11" height="11" rx="2" />
          <path d="M15 9V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h3" />
        </svg>
        <span>{{ copied ? 'Ссылка скопирована' : 'Скопировать ссылку' }}</span>
      </button>
      <p v-if="copyError" class="copy-error">{{ copyError }}</p>
    </section>

    <div class="section-head">
      <h2>Как это работает</h2>
      <span>3 шага</span>
    </div>

    <ol class="earn-steps">
      <li class="panel">
        <span class="step-num">01</span>
        <div>
          <b>Скопируйте ссылку</b>
          <p>Она уже привязана к вашему Telegram ID {{ user.id ?? '—' }}.</p>
        </div>
      </li>
      <li class="panel">
        <span class="step-num">02</span>
        <div>
          <b>Отправьте другу</b>
          <p>Друг открывает бота и запускает приложение по ссылке.</p>
        </div>
      </li>
      <li class="panel">
        <span class="step-num">03</span>
        <div>
          <b>Заберите 10 ★</b>
          <p>Бонус приходит на баланс, как только друг впервые запускает бота.</p>
        </div>
      </li>
    </ol>

    <p class="earn-note">
      Награда начисляется один раз за каждого нового пользователя. Повторные запуски по одной
      ссылке бонус не создают.
    </p>
  </div>
</template>

<style scoped>
.earn-view {
  padding-top: 10px;
}
.view-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}
.head-balance {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 10px;
  border-radius: 999px;
  border: 1px solid rgba(255, 207, 90, 0.2);
  background: rgba(10, 7, 3, 0.7);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  color: var(--gold-200);
  white-space: nowrap;
}
.head-balance svg {
  width: 14px;
  height: 14px;
}

.earn-hero {
  position: relative;
  margin-top: 16px;
  padding: 18px 14px 14px;
  border-radius: 24px;
  overflow: hidden;
  background:
    radial-gradient(90% 70% at 50% -10%, rgba(255, 190, 40, 0.24), transparent 62%),
    linear-gradient(180deg, #251809, #0f0a04 62%, #090603);
}
.earn-orbit {
  position: absolute;
  top: -90px;
  left: 50%;
  width: 320px;
  height: 320px;
  transform: translateX(-50%);
  border-radius: 50%;
  background: repeating-conic-gradient(from 0deg, rgba(255, 207, 90, 0.08) 0deg 8deg, transparent 8deg 16deg);
  mask-image: radial-gradient(circle, #000 20%, transparent 70%);
  -webkit-mask-image: radial-gradient(circle, #000 20%, transparent 70%);
  animation: orbit-spin 26s linear infinite;
  pointer-events: none;
}
@keyframes orbit-spin {
  to {
    transform: translateX(-50%) rotate(360deg);
  }
}
.referral-mark {
  position: relative;
  width: 92px;
  height: 92px;
  margin: 0 auto 8px;
  filter: drop-shadow(0 8px 24px rgba(255, 170, 30, 0.35));
}
.referral-mark svg {
  width: 100%;
  height: 100%;
}
.earn-badge {
  position: relative;
  z-index: 2;
  display: block;
  width: fit-content;
  margin: 0 auto 8px;
  padding: 3px 9px;
  border-radius: 999px;
  border: 1px solid rgba(255, 207, 90, 0.28);
  background: rgba(255, 207, 90, 0.08);
  font-size: 9px;
  font-weight: 800;
  letter-spacing: 0.12em;
  color: var(--gold-200);
}
.earn-hero h2 {
  position: relative;
  z-index: 2;
  font-size: 23px;
  line-height: 1.08;
  letter-spacing: -0.02em;
  text-align: center;
}
.earn-sub {
  position: relative;
  z-index: 2;
  max-width: 310px;
  margin: 8px auto 0;
  font-size: 11px;
  line-height: 1.45;
  color: var(--ink-400);
  text-align: center;
}
.ref-box {
  position: relative;
  z-index: 2;
  margin: 14px 0 10px;
  padding: 9px 11px;
  border-radius: 12px;
  border: 1px solid rgba(255, 207, 90, 0.14);
  background: rgba(4, 3, 1, 0.55);
}
.ref-label {
  display: block;
  margin-bottom: 4px;
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.ref-box code {
  display: block;
  overflow: hidden;
  font-family: 'SF Pro Display', monospace;
  font-size: 10px;
  line-height: 1.4;
  color: var(--gold-100);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.copy-error {
  margin-top: 8px;
  font-size: 9.5px;
  color: #ff9aa0;
  text-align: center;
}

.earn-steps {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.earn-steps li {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  padding: 11px 12px;
  border-radius: 15px;
}
.step-num {
  font-size: 17px;
  font-weight: 800;
  line-height: 1;
  color: var(--gold-500);
  opacity: 0.75;
}
.earn-steps b {
  display: block;
  font-size: 12px;
  font-weight: 700;
}
.earn-steps p {
  margin-top: 3px;
  font-size: 10px;
  line-height: 1.4;
  color: var(--ink-400);
}
.earn-note {
  margin: 13px 4px 0;
  font-size: 9px;
  line-height: 1.5;
  color: var(--ink-500);
}
</style>
