<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import GiftAnimation from '@/components/GiftAnimation.vue'
import { CASES, findCase } from '@/lib/cases'
import { giftMeta } from '@/lib/giftMeta'
import { gamesApi } from '@/lib/api'
import { useUserStore } from '@/stores/user'
import { formatMultiplier, formatStars } from '@/lib/format'
import { useSound } from '@/lib/sound'

const CELL_W = 104
const CELL_GAP = 10
const STEP = CELL_W + CELL_GAP
const REEL_LENGTH = 16
const WIN_INDEX = 13
const SPIN_MS = 6000

const user = useUserStore()
const { playWin } = useSound()

const activeCaseId = ref(CASES[0].id)
const activeCase = computed(() => findCase(activeCaseId.value))

const reel = ref(buildReel(CASES[0], CASES[0].cover))
const stripStyle = ref({ transform: 'translate3d(0,0,0)', transition: 'none' })
const idleMarquee = ref(true)
const viewport = ref(null)
const strip = ref(null)

const loading = ref(false)
const spinning = ref(false)
const result = ref(null)
const error = ref('')
const notice = ref(false)
const now = ref(Date.now())

let settleTimer = null
let clockTimer = null

const busy = computed(() => loading.value || spinning.value)
const stripItems = computed(() => [...reel.value, ...reel.value])
const cooldownLeft = computed(() => Math.max(0, Math.ceil((user.cooldownUntil - now.value) / 1000)))
const canOpen = computed(
  () =>
    !busy.value &&
    cooldownLeft.value === 0 &&
    !user.isBanned &&
    user.balance >= activeCase.value.price,
)

function caseWinnerArt(entry) {
  return entry.cover
}

function pickWeighted(prizes) {
  const total = prizes.reduce((sum, prize) => sum + prize.chance, 0)
  let roll = Math.random() * total
  for (const prize of prizes) {
    roll -= prize.chance
    if (roll <= 0) return prize.name
  }
  return prizes[prizes.length - 1].name
}

function buildReel(entry, winnerName, nearName = null) {
  const arts = entry.prizes.map((prize) => prize.name)
  const list = Array.from({ length: REEL_LENGTH }, () => arts[Math.floor(Math.random() * arts.length)])
  list[WIN_INDEX] = winnerName
  if (nearName && nearName !== winnerName) {
    const nearIndex = WIN_INDEX + (Math.random() < 0.5 ? 1 : -1)
    if (nearIndex >= 0 && nearIndex < REEL_LENGTH) list[nearIndex] = nearName
  }
  return list
}

function clearTimers() {
  if (settleTimer) {
    clearTimeout(settleTimer)
    settleTimer = null
  }
}

function selectCase(id) {
  if (busy.value || id === activeCaseId.value) return
  activeCaseId.value = id
  result.value = null
  error.value = ''
  reel.value = buildReel(activeCase.value, caseWinnerArt(activeCase.value))
  stripStyle.value = { transform: 'translate3d(0,0,0)', transition: 'none' }
  idleMarquee.value = true
}

function targetTransform(index) {
  const width = viewport.value?.clientWidth || 360
  const center = width / 2
  const jitter = Math.round((Math.random() - 0.5) * (CELL_W * 0.4))
  const shift = center - (index * STEP + CELL_W / 2) + jitter
  return `translate3d(${Math.round(shift)}px, 0, 0)`
}

async function openCase() {
  return openCaseLegacy()
}

async function openCaseLegacy() {
  if (busy.value) return
  if (cooldownLeft.value > 0) {
    error.value = `Кейс будет доступен через ${cooldownLeft.value} с`
    return
  }
  if (user.isBanned) {
    error.value = 'Аккаунт заблокирован'
    return
  }
  if (user.balance < activeCase.value.price) {
    error.value = 'Недостаточно звёзд. Пополните баланс во вкладке «Пополнить».'
    return
  }

  error.value = ''
  result.value = null
  loading.value = true
  clearTimers()

  try {
    const response = await gamesApi.case({
      case_id: activeCase.value.id,
      bet: activeCase.value.price,
    })
    user.applyWallet(response)

    const prize = response.prize || {}
    const art = prize.art || prize.name || activeCase.value.cover
    const meta = giftMeta(art)
    const nearArt = prize.near_miss?.art || null

    reel.value = buildReel(activeCase.value, art, nearArt)
    idleMarquee.value = false
    stripStyle.value = { transform: 'translate3d(0,0,0)', transition: 'none' }
    await nextTick()
    if (strip.value) void strip.value.offsetWidth

    stripStyle.value = {
      transform: targetTransform(WIN_INDEX),
      transition: `transform ${SPIN_MS}ms cubic-bezier(0.12, 0.72, 0.13, 1)`,
    }
    loading.value = false
    spinning.value = true

    settleTimer = setTimeout(() => {
      spinning.value = false
      const value = Number(prize.value) || 0
      result.value = {
        name: prize.name,
        art,
        label: prize.label || meta.label,
        tier: prize.tier || meta.tier,
        multiplier: Number(prize.multiplier) || 0,
        value,
        payout: Number(prize.payout) || 0,
        caseName: activeCase.value.name,
        at: Date.now(),
      }
      if (value > 0) playWin()
    }, SPIN_MS + 120)
  } catch (requestError) {
    loading.value = false
    if (requestError?.status === 429 && requestError.retryAfter) {
      user.cooldownUntil = Date.now() + requestError.retryAfter * 1000
    }
    error.value = requestError?.message || 'Не удалось открыть кейс'
  }
}

onMounted(() => {
  clockTimer = setInterval(() => {
    now.value = Date.now()
  }, 500)
})

onBeforeUnmount(() => {
  clearTimers()
  if (clockTimer) clearInterval(clockTimer)
})
</script>

<template>
  <div class="page cases-view">
    <div class="cases-bg" aria-hidden="true"></div>

    <header class="view-head">
      <div>
        <p class="eyebrow">Jackpot Casino · стол 01</p>
        <h1 class="page-title">Кейсы</h1>
        <p class="page-sub">Семь кейсов, вертикальная лента карточек и честные шансы на сервере.</p>
      </div>
      <div class="head-balance">
        <span class="coin">★</span>
        <b>{{ formatStars(user.balance) }}</b>
      </div>
    </header>

    <div class="case-list">
      <button
        v-for="entry in CASES"
        :key="entry.id"
        type="button"
        class="case-card"
        :class="{ active: entry.id === activeCaseId }"
        :style="{ '--case-accent': entry.accent }"
        :disabled="busy"
        @click="selectCase(entry.id)"
      >
        <span class="case-art">
          <GiftAnimation :name="entry.cover" :speed="0.8" />
          <span class="case-price">{{ formatStars(entry.price) }} ★</span>
        </span>
        <span class="case-copy">
          <span class="case-kicker">{{ entry.tagline }}</span>
          <span class="case-name">{{ entry.name }}</span>
          <span class="case-odds">
            <span v-for="prize in entry.prizes" :key="prize.name" class="odds-row">
              <span class="odds-art"><GiftAnimation :name="prize.name" lite /></span>
              <span class="odds-name">{{ giftMeta(prize.name).label }}</span>
              <span class="odds-track"><i :style="{ width: `${prize.chance}%` }"></i></span>
              <b>{{ prize.chance }}%</b>
            </span>
          </span>
        </span>
        <span class="case-arrow" aria-hidden="true">→</span>
      </button>
    </div>

    <section class="panel reel-panel">
      <div class="reel-topline">
        <div>
          <span class="reel-name">{{ activeCase.name }}</span>
          <span class="reel-tag">{{ activeCase.tagline }}</span>
        </div>
        <div class="reel-price">
          <span>Цена</span>
          <b><span class="coin">★</span>{{ formatStars(activeCase.price) }}</b>
        </div>
      </div>

      <div ref="viewport" class="reel-viewport" :class="{ spinning }">
        <div ref="strip" class="reel-strip" :class="{ idle: idleMarquee && !spinning }" :style="stripStyle">
          <div
            v-for="(name, index) in stripItems"
            :key="`${index}-${name}`"
            class="reel-cell"
            :class="{ winner: result && !spinning && index === WIN_INDEX }"
          >
            <GiftAnimation :name="name" :speed="0.7" :lite="idleMarquee || index >= REEL_LENGTH" :paused="idleMarquee" />
            <span class="cell-glow" aria-hidden="true"></span>
          </div>
        </div>

        <div class="reel-fade reel-fade-left" aria-hidden="true"></div>
        <div class="reel-fade reel-fade-right" aria-hidden="true"></div>
        <div class="reel-marker" aria-hidden="true"><span></span></div>

        <div v-if="loading" class="loading-veil">
          <div class="veil-inner">
            <span class="spinner"></span>
            <span>Сервер крутит</span>
          </div>
        </div>
      </div>

      <div class="reel-controls">
        <div class="cooldown-line" :class="{ idle: cooldownLeft === 0 }">
          <span>Статус</span>
          <b>{{ cooldownLeft > 0 ? `Открытие через ${cooldownLeft} с` : 'Готов к открытию' }}</b>
        </div>

        <button class="btn btn-gold btn-block" type="button" :disabled="busy" @click="openCase">
          <span>Открыть кейс</span>
          <span class="btn-price">{{ formatStars(activeCase.price) }} ★</span>
        </button>
        <p v-if="error" class="error-line">{{ error }}</p>
      </div>
    </section>

    <transition name="result-pop">
      <section v-if="result" class="result-show panel" :class="result.value > 0 ? 'won' : 'lost'">
        <div class="result-art">
          <GiftAnimation :name="result.art" :speed="1" eager />
        </div>
        <div class="result-main">
          <span class="eyebrow">Выпало</span>
          <h3>{{ result.label }}</h3>
          <p>{{ result.caseName }} · сохранено в инвентарь</p>
        </div>
        <div class="result-payout">
          <span>Цена</span>
          <b>{{ formatStars(result.value) }} ★</b>
        </div>
      </section>
    </transition>

    <div class="section-head">
      <h2>Честность</h2>
      <span>server-side</span>
    </div>
    <div class="fair-card panel">
      <p>
        Шансы каждого кейса зашиты в бэкенд и приходят в каталоге. Клиент не выбирает приз и не
        считает выплату: он только проигрывает ленту по уже известному результату.
      </p>
      <div class="fair-badges">
        <span>RNG: secrets</span>
        <span>initData: HMAC</span>
        <span>статус: пауза</span>
      </div>
    </div>

    <Teleport to="body">
      <div v-if="notice" class="notice-overlay" @click.self="notice = false">
          <div class="notice-card panel">
            <span class="notice-mark" aria-hidden="true">!</span>
            <b>ВРЕМЕННО НЕ РАБОТАЕТ</b>
            <p>Кейсы ушли на доработку каталога. Пока пробуйте «Апгрейд» и остальные столы.</p>
            <div class="notice-actions">
              <router-link to="/" class="btn btn-gold btn-sm" @click="notice = false">В главное меню</router-link>
              <button class="btn btn-ghost btn-sm" type="button" @click="notice = false">Понятно</button>
            </div>
          </div>
        </div>
    </Teleport>
  </div>
</template>

<style scoped>
.cases-view {
  position: relative;
  isolation: isolate;
  padding-top: 10px;
}
.cases-bg {
  position: absolute;
  z-index: -1;
  top: -70px;
  left: -16px;
  right: -16px;
  height: 420px;
  background-image: url('/assets/img/roulette-bg-image-CZTNvG9K.webp');
  background-size: cover;
  background-position: center 28%;
  opacity: 0.3;
  filter: saturate(0.75) contrast(1.05);
  mask-image: linear-gradient(180deg, #000 0%, #000 44%, transparent 100%);
  -webkit-mask-image: linear-gradient(180deg, #000 0%, #000 44%, transparent 100%);
  pointer-events: none;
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
.coin {
  color: var(--gold-400);
  font-size: 11px;
}

.case-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: 16px;
}
.case-card {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 9px;
  border-radius: 17px;
  border: 1px solid rgba(255, 207, 90, 0.1);
  background:
    radial-gradient(90% 80% at 8% 0%, color-mix(in srgb, var(--case-accent) 10%, transparent), transparent 62%),
    linear-gradient(180deg, rgba(35, 24, 11, 0.9), rgba(12, 8, 4, 0.94));
  text-align: left;
  transition: transform 0.16s, border-color 0.16s, box-shadow 0.16s;
}
.case-card:hover:not(:disabled) {
  transform: translateY(-1px);
  border-color: color-mix(in srgb, var(--case-accent) 40%, transparent);
}
.case-card.active {
  border-color: var(--case-accent);
  box-shadow:
    inset 0 0 26px color-mix(in srgb, var(--case-accent) 10%, transparent),
    0 0 18px color-mix(in srgb, var(--case-accent) 14%, transparent);
}
.case-art {
  position: relative;
  display: block;
  width: 62px;
  height: 62px;
  flex: none;
  border-radius: 13px;
  background:
    radial-gradient(circle at 50% 30%, rgba(255, 255, 255, 0.08), transparent 64%),
    rgba(0, 0, 0, 0.22);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.05);
  overflow: hidden;
}
.case-price {
  position: absolute;
  right: 3px;
  bottom: 3px;
  padding: 1px 4px;
  border-radius: 4px;
  background: rgba(6, 4, 2, 0.85);
  font-size: 7px;
  font-weight: 800;
  color: var(--gold-200);
}
.case-copy {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  gap: 2px;
}
.case-kicker {
  font-size: 7px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.case-name {
  font-size: 13px;
  font-weight: 700;
  color: var(--ink-100);
}
.case-odds {
  display: flex;
  flex-direction: column;
  gap: 3px;
  margin-top: 4px;
}
.odds-row {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 8px;
  color: var(--ink-400);
}
.odds-art {
  display: block;
  width: 16px;
  height: 16px;
  flex: none;
}
.odds-name {
  width: 52px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.odds-track {
  position: relative;
  display: block;
  height: 3px;
  flex: 1;
  min-width: 30px;
  border-radius: 2px;
  background: rgba(255, 255, 255, 0.07);
  overflow: hidden;
}
.odds-track i {
  position: absolute;
  inset: 0 auto 0 0;
  border-radius: 2px;
  background: linear-gradient(90deg, color-mix(in srgb, var(--case-accent) 45%, transparent), var(--case-accent));
}
.odds-row b {
  width: 26px;
  font-size: 8px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--gold-300);
  text-align: right;
}
.case-arrow {
  flex: none;
  font-size: 14px;
  color: var(--case-accent);
  opacity: 0.7;
}

.reel-panel {
  margin-top: 10px;
  padding: 12px 0 14px;
  border-radius: 22px;
  overflow: hidden;
}
.reel-topline {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 2px 14px 10px;
}
.reel-name {
  display: block;
  font-size: 14px;
  font-weight: 700;
}
.reel-tag {
  display: block;
  margin-top: 1px;
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.reel-price {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 1px;
}
.reel-price > span {
  font-size: 8px;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.reel-price b {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  font-variant-numeric: tabular-nums;
  color: var(--gold-200);
}
.reel-price .coin {
  font-size: 10px;
}

.reel-viewport {
  position: relative;
  height: 128px;
  overflow: hidden;
  border-top: 1px solid rgba(255, 207, 90, 0.12);
  border-bottom: 1px solid rgba(255, 207, 90, 0.12);
  background:
    radial-gradient(90% 130% at 50% 0%, rgba(255, 180, 40, 0.14), transparent 66%),
    linear-gradient(180deg, #0b0703, #060402);
}
.reel-viewport::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: 1;
  background: repeating-linear-gradient(90deg, rgba(255, 255, 255, 0.025) 0 1px, transparent 1px 26px);
  pointer-events: none;
}
.reel-strip {
  position: absolute;
  top: 0;
  left: 0;
  display: flex;
  gap: 10px;
  height: 128px;
  padding: 12px 0;
  will-change: transform;
}
.reel-strip.idle {
  animation: reel-idle 48s linear infinite;
}
@keyframes reel-idle {
  to {
    transform: translate3d(-50%, 0, 0);
  }
}
.reel-cell {
  position: relative;
  width: 104px;
  height: 104px;
  flex: none;
  border-radius: 14px;
  background:
    radial-gradient(circle at 50% 32%, rgba(255, 255, 255, 0.08), transparent 62%),
    linear-gradient(180deg, rgba(40, 27, 12, 0.94), rgba(14, 9, 4, 0.96));
  box-shadow:
    inset 0 0 0 1px rgba(255, 207, 90, 0.14),
    inset 0 -8px 18px rgba(0, 0, 0, 0.4);
  transition: box-shadow 0.3s;
}
.reel-cell.winner {
  box-shadow:
    inset 0 0 0 2px var(--gold-400),
    0 0 26px rgba(255, 190, 40, 0.45);
}
.cell-glow {
  position: absolute;
  inset: -20%;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(255, 207, 90, 0.16), transparent 62%);
  opacity: 0;
  transition: opacity 0.3s;
}
.reel-cell.winner .cell-glow {
  opacity: 1;
}
.reel-fade {
  position: absolute;
  top: 0;
  bottom: 0;
  z-index: 5;
  width: 46px;
  pointer-events: none;
}
.reel-fade-left {
  left: 0;
  background: linear-gradient(90deg, #080502 8%, transparent);
}
.reel-fade-right {
  right: 0;
  background: linear-gradient(270deg, #080502 8%, transparent);
}
.reel-marker {
  position: absolute;
  z-index: 6;
  top: 0;
  bottom: 0;
  left: 50%;
  width: 118px;
  transform: translateX(-50%);
  pointer-events: none;
  border-left: 1px solid rgba(255, 207, 90, 0.55);
  border-right: 1px solid rgba(255, 207, 90, 0.55);
  box-shadow: inset 0 0 24px rgba(255, 170, 30, 0.1);
}
.reel-marker::before,
.reel-marker::after {
  content: '';
  position: absolute;
  left: 50%;
  width: 0;
  height: 0;
  transform: translateX(-50%);
  border-left: 7px solid transparent;
  border-right: 7px solid transparent;
}
.reel-marker::before {
  top: 0;
  border-top: 8px solid var(--gold-400);
}
.reel-marker::after {
  bottom: 0;
  border-bottom: 8px solid var(--gold-400);
}
.reel-marker span {
  position: absolute;
  top: 6px;
  left: 50%;
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #fff3bf;
  box-shadow: 0 0 10px #ffcf5a;
  transform: translateX(-50%);
}

.reel-controls {
  padding: 10px 14px 0;
}
.cooldown-line {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-bottom: 8px;
  font-size: 9px;
  color: var(--ink-400);
}
.cooldown-line b {
  margin-left: auto;
  font-variant-numeric: tabular-nums;
  color: var(--gold-200);
}
.cooldown-line.idle b {
  color: var(--ink-300);
}
.cooldown-track {
  position: relative;
  width: 72px;
  height: 3px;
  order: -1;
  border-radius: 2px;
  background: rgba(255, 255, 255, 0.08);
  overflow: hidden;
}
.cooldown-track i {
  position: absolute;
  inset: 0 auto 0 0;
  border-radius: 2px;
  background: linear-gradient(90deg, var(--gold-500), var(--gold-300));
}
.btn-price {
  position: absolute;
  right: 14px;
  top: 50%;
  transform: translateY(-50%);
  padding: 3px 7px;
  border-radius: 7px;
  background: rgba(80, 48, 0, 0.18);
  font-size: 10px;
  letter-spacing: 0.04em;
}
.error-line {
  margin-top: 8px;
  padding: 8px 10px;
  border-radius: 10px;
  border: 1px solid rgba(255, 77, 94, 0.3);
  background: rgba(255, 77, 94, 0.08);
  font-size: 10.5px;
  line-height: 1.4;
  color: #ffb9be;
}

.result-show {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 10px;
  padding: 12px;
  border-radius: 18px;
}
.result-show.won {
  border-color: rgba(255, 207, 90, 0.35);
  box-shadow:
    inset 0 0 30px rgba(255, 170, 30, 0.08),
    0 0 30px rgba(255, 170, 30, 0.1);
}
.result-art {
  width: 68px;
  height: 68px;
  flex: none;
}
.result-main {
  min-width: 0;
}
.result-main h3 {
  margin-top: 2px;
  font-size: 17px;
  font-weight: 700;
}
.result-main p {
  margin-top: 2px;
  overflow: hidden;
  font-size: 10px;
  color: var(--ink-400);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.result-payout {
  display: flex;
  margin-left: auto;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
  flex: none;
}
.result-payout span {
  font-size: 8px;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.result-payout b {
  font-size: 17px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--gold-200);
  text-shadow: 0 0 18px rgba(255, 190, 40, 0.4);
}
.result-pop-enter-active {
  transition: opacity 0.3s ease, transform 0.3s cubic-bezier(0.2, 0.9, 0.3, 1.2);
}
.result-pop-enter-from {
  opacity: 0;
  transform: translateY(10px) scale(0.97);
}

.fair-card {
  padding: 12px;
  border-radius: 15px;
}
.fair-card p {
  font-size: 9.5px;
  line-height: 1.55;
  color: var(--ink-400);
}
.fair-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 8px;
}
.fair-badges span {
  padding: 3px 7px;
  border-radius: 6px;
  border: 1px solid rgba(255, 207, 90, 0.14);
  background: rgba(255, 207, 90, 0.05);
  font-size: 8px;
  font-weight: 700;
  color: var(--gold-300);
}

.cooldown-line.parked b {
  color: #ff9aa0;
}
.notice-overlay {
  position: fixed;
  inset: 0;
  z-index: 90;
  display: grid;
  place-items: center;
  padding: 24px;
  background: rgba(4, 3, 1, 0.78);
  backdrop-filter: blur(5px);
  -webkit-backdrop-filter: blur(5px);
}
.notice-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  width: 100%;
  max-width: 330px;
  padding: 22px 18px 18px;
  border-radius: 22px;
  text-align: center;
}
.notice-mark {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  border: 1px solid rgba(255, 190, 40, 0.5);
  background: rgba(255, 170, 30, 0.08);
  font-size: 22px;
  font-weight: 800;
  color: var(--gold-300);
}
.notice-card b {
  font-size: 15px;
  font-weight: 800;
  letter-spacing: 0.1em;
  color: var(--gold-100);
}
.notice-card p {
  font-size: 11px;
  line-height: 1.5;
  color: var(--ink-400);
}
.notice-actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 7px;
  width: 100%;
  margin-top: 6px;
}
.notice-actions .btn {
  height: 40px;
}

@media (max-width: 380px) {
  .case-art {
    width: 54px;
    height: 54px;
  }
  .odds-name {
    width: 44px;
  }
}
</style>
