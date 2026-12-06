<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import GiftAnimation from '@/components/GiftAnimation.vue'
import { SLOT_SYMBOLS } from '@/lib/cases'
import { giftMeta } from '@/lib/giftMeta'
import { gamesApi } from '@/lib/api'
import { useUserStore } from '@/stores/user'
import { formatStars, formatMultiplier } from '@/lib/format'
import { useSound } from '@/lib/sound'

const POOL = SLOT_SYMBOLS.map((entry) => entry.name)

const user = useUserStore()
const { playWin } = useSound()

const stake = ref(100)
const phase = ref('idle') // idle | loading | spinning | settled
const reels = ref([POOL[2], POOL[1], POOL[5]])
const ghosts = ref(['⭐', '🐸', '🦠'])
const spinningReels = ref([false, false, false])
const result = ref(null)
const error = ref('')
const history = ref([])

let ghostTimer = null
let timeouts = []

const busy = computed(() => phase.value === 'loading' || phase.value === 'spinning')
const canSpin = computed(() => !busy.value && !user.isBanned && user.balance >= stake.value)
const winning = computed(() => Boolean(result.value?.win))
const statusLine = computed(() => {
  if (phase.value === 'loading') return 'Сервер раскручивает барабаны'
  if (phase.value === 'spinning') return 'Барабаны идут'
  if (phase.value === 'settled') return result.value?.win ? result.value.line : 'Пустая линия'
  return 'Слот готов'
})

function setStake(value) {
  const next = Math.max(1, Math.min(2000, Math.round(Number(value) || 1)))
  stake.value = next
}

function onStakeInput(event) {
  const next = Number(event.target.value)
  if (Number.isFinite(next)) setStake(next)
}

function randomSymbol() {
  return POOL[Math.floor(Math.random() * POOL.length)]
}

function clearTimers() {
  if (ghostTimer) {
    clearInterval(ghostTimer)
    ghostTimer = null
  }
  for (const timer of timeouts) clearTimeout(timer)
  timeouts = []
}

function schedule(fn, delay) {
  const timer = setTimeout(fn, delay)
  timeouts.push(timer)
  return timer
}

function settleReel(index, name) {
  reels.value = reels.value.map((symbol, idx) => (idx === index ? name : symbol))
  spinningReels.value = spinningReels.value.map((value, idx) => (idx === index ? false : value))
}

async function spin() {
  if (busy.value) return
  if (user.balance < stake.value) {
    error.value = 'Недостаточно звёзд для ставки'
    return
  }

  error.value = ''
  result.value = null
  phase.value = 'loading'
  clearTimers()

  try {
    const response = await gamesApi.slots({ bet: stake.value })
    user.applyWallet(response)

    const finalReels = Array.isArray(response.reels) && response.reels.length === 3
      ? response.reels
      : [randomSymbol(), randomSymbol(), randomSymbol()]

    phase.value = 'spinning'
    spinningReels.value = [true, true, true]

    ghostTimer = setInterval(() => {
      ghosts.value = [randomSymbol(), randomSymbol(), randomSymbol()].map((name) => giftMeta(name).emoji)
    }, 80)

    schedule(() => settleReel(0, finalReels[0]), 1050)
    schedule(() => settleReel(1, finalReels[1]), 1450)
    schedule(() => settleReel(2, finalReels[2]), 1850)

    schedule(() => {
      if (ghostTimer) {
        clearInterval(ghostTimer)
        ghostTimer = null
      }
      spinningReels.value = [false, false, false]
      const settled = {
        reels: finalReels,
        win: Boolean(response.win),
        multiplier: Number(response.multiplier) || 0,
        payout: Number(response.payout) || 0,
        line: response.line || 'Пустая линия',
        at: Date.now(),
      }
      result.value = settled
      phase.value = 'settled'
      if (settled.payout > 0) {
        playWin()
      }
      history.value = [settled, ...history.value].slice(0, 6)
    }, 2250)
  } catch (requestError) {
    phase.value = 'idle'
    error.value = requestError?.message || 'Не удалось прокрутить слоты'
  }
}

function highlightClass(name) {
  if (!winning.value || !result.value?.win) return ''
  return 'hit'
}

onBeforeUnmount(clearTimers)
</script>

<template>
  <div class="page slots-view">
    <header class="view-head">
      <div>
        <p class="eyebrow">Jackpot Casino · стол 05</p>
        <h1 class="page-title">Слоты</h1>
        <p class="page-sub">Три барабана, шесть символов. Три в линию — множитель символа.</p>
      </div>
      <div class="head-balance">
        <span class="coin"></span>
        <b>{{ formatStars(user.balance) }}</b>
      </div>
    </header>

    <section class="panel slots-panel">
      <div class="machine-art" aria-hidden="true">
        <GiftAnimation name="slot-machine-sticker-h-Hzp_eD" :speed="0.6" :loop="true" />
      </div>

      <div class="slots-head">
        <span class="slots-brand">JACKPOT</span>
        <span class="slots-status" :class="phase">{{ statusLine }}</span>
        <span class="slots-lamp" :class="{ on: phase === 'spinning' || winning }"></span>
      </div>

      <div class="machine">
        <div class="machine-top">
          <span class="lamp"></span>
          <span class="machine-name">JACKPOT CASINO</span>
          <span class="lamp"></span>
        </div>

        <div class="reel-frame">
          <div class="payline" aria-hidden="true">
            <span class="line"></span>
            <span class="line-mark left"></span>
            <span class="line-mark right"></span>
          </div>

          <div class="reels">
            <div
              v-for="(symbol, index) in reels"
              :key="index"
              class="reel-window"
              :class="{
                spinning: spinningReels[index],
                hit: winning,
                [highlightClass(symbol)]: winning,
              }"
            >
              <div v-if="spinningReels[index]" class="reel-ghost">
                {{ ghosts[index] }}
              </div>
              <GiftAnimation
                v-else
                :name="symbol"
                :speed="1"
                :loop="!spinningReels[index]"
                eager
              />
              <span class="reel-glass" aria-hidden="true"></span>
            </div>
          </div>
        </div>

        <div class="machine-bottom">
          <span class="machine-led" :class="{ live: busy }"></span>
          <span>{{ winning ? 'LINE PAY' : 'INSERT CREDIT' }}</span>
          <span class="machine-led" :class="{ live: busy }"></span>
        </div>

        <div v-if="phase === 'loading'" class="loading-veil">
          <div class="veil-inner">
            <span class="spinner"></span>
            <span>Сервер крутит</span>
          </div>
        </div>
      </div>

      <transition name="result-slot">
        <div v-if="result" class="slot-result" :class="result.win ? 'won' : 'lost'">
          <div>
            <span class="eyebrow">{{ result.win ? 'Линия' : 'Итог' }}</span>
            <b>{{ result.line }}</b>
          </div>
          <div class="slot-result-pay">
            <span v-if="result.win">{{ formatMultiplier(result.multiplier) }}</span>
            <b>{{ result.payout > 0 ? `+${formatStars(result.payout)}` : '0' }}</b>
          </div>
        </div>
      </transition>

      <div v-if="error" class="error-line">{{ error }}</div>

      <div class="slot-controls">
        <div class="bet-row">
          <label class="stake-field">
            <span>Ставка</span>
            <input
              class="input"
              type="number"
              inputmode="numeric"
              min="1"
              max="2000"
              step="10"
              :value="stake"
              :disabled="busy"
              @input="onStakeInput"
              @blur="setStake(stake)"
            />
          </label>
          <button class="btn btn-gold spin-btn" type="button" :disabled="!canSpin" @click="spin">
            <span v-if="busy" class="spinner-dot"></span>
            <span v-else class="spin-icon" aria-hidden="true">⟳</span>
            <span>{{ phase === 'spinning' ? 'Крутим…' : phase === 'loading' ? 'Запрос…' : 'Крутить' }}</span>
          </button>
        </div>
        <div class="bet-presets">
          <button
            v-for="preset in [100, 250, 500, 1000]"
            :key="preset"
            type="button"
            :class="{ active: stake === preset }"
            :disabled="busy"
            @click="setStake(preset)"
          >
            {{ preset }}
          </button>
        </div>
      </div>
    </section>

    <div class="section-head">
      <h2>Таблица символов</h2>
      <span>три в линию</span>
    </div>

    <div class="symbol-table">
      <div v-for="symbol in SLOT_SYMBOLS" :key="symbol.name" class="symbol-row">
        <div class="symbol-art">
          <GiftAnimation :name="symbol.name" :speed="0.8" />
        </div>
        <div class="symbol-info">
          <b>{{ giftMeta(symbol.name).label }}</b>
          <span>шанс {{ symbol.weight }}%</span>
        </div>
        <div class="symbol-pay">
          <b>{{ symbol.multiplier }}×</b>
          <span>за линию</span>
        </div>
      </div>
    </div>

    <div class="pair-note panel">
      <span>×1.50</span>
      <p>Два одинаковых символа в линии возвращают полторы ставки. Пустая линия — ставка уходит в банк.</p>
    </div>

    <div v-if="history.length" class="section-head">
      <h2>Прокруты</h2>
      <span>сессия</span>
    </div>
    <ul v-if="history.length" class="slot-history panel">
      <li v-for="row in history" :key="row.at">
        <span class="hist-symbols">
          <span v-for="(name, index) in row.reels" :key="index">{{ giftMeta(name).emoji }}</span>
        </span>
        <span class="hist-line">{{ row.line }}</span>
        <b :class="{ win: row.payout > 0 }">{{ row.payout > 0 ? `+${formatStars(row.payout)}` : '—' }}</b>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.slots-view {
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

.slots-panel {
  position: relative;
  margin-top: 16px;
  padding: 12px;
  border-radius: 22px;
  overflow: hidden;
}
.machine-art {
  position: absolute;
  top: -18px;
  right: -22px;
  width: 170px;
  height: 170px;
  opacity: 0.16;
  filter: saturate(1.2);
  pointer-events: none;
}
.slots-head {
  position: relative;
  z-index: 2;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 2px 10px;
}
.slots-brand {
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.22em;
  color: var(--gold-300);
}
.slots-status {
  font-size: 8.5px;
  font-weight: 600;
  color: var(--ink-500);
}
.slots-status.spinning {
  color: var(--gold-300);
}
.slots-status.settled {
  color: var(--ink-300);
}
.slots-lamp {
  width: 6px;
  height: 6px;
  margin-left: auto;
  border-radius: 50%;
  background: rgba(255, 207, 90, 0.2);
}
.slots-lamp.on {
  background: var(--gold-300);
  box-shadow: 0 0 10px rgba(255, 207, 90, 0.8);
}

.machine {
  position: relative;
  z-index: 2;
  padding: 10px 10px 9px;
  border-radius: 18px;
  border: 1px solid rgba(255, 207, 90, 0.28);
  background:
    radial-gradient(80% 50% at 50% 0%, rgba(255, 190, 40, 0.12), transparent 62%),
    linear-gradient(180deg, #2a1a08, #120c04 58%, #0a0603);
  box-shadow:
    inset 0 1px 0 rgba(255, 232, 170, 0.18),
    inset 0 -14px 30px rgba(0, 0, 0, 0.55),
    0 14px 32px rgba(0, 0, 0, 0.45);
}
.machine-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 4px 8px;
}
.machine-name {
  font-size: 8px;
  font-weight: 800;
  letter-spacing: 0.32em;
  color: rgba(255, 224, 150, 0.72);
}
.lamp {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #ffcf5a;
  box-shadow: 0 0 8px rgba(255, 190, 40, 0.7);
}
.reel-frame {
  position: relative;
  padding: 7px;
  border-radius: 12px;
  background: linear-gradient(180deg, #050302, #0d0803);
  box-shadow:
    inset 0 0 0 1px rgba(255, 207, 90, 0.18),
    inset 0 6px 18px rgba(0, 0, 0, 0.8);
}
.payline {
  position: absolute;
  left: 3px;
  right: 3px;
  top: 50%;
  z-index: 6;
  height: 1px;
  pointer-events: none;
}
.payline .line {
  position: absolute;
  left: 8%;
  right: 8%;
  top: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(255, 207, 90, 0.8), transparent);
  box-shadow: 0 0 10px rgba(255, 190, 40, 0.6);
}
.line-mark {
  position: absolute;
  top: -4px;
  width: 0;
  height: 0;
  border-top: 4px solid transparent;
  border-bottom: 4px solid transparent;
}
.line-mark.left {
  left: 2px;
  border-left: 6px solid var(--gold-400);
}
.line-mark.right {
  right: 2px;
  border-right: 6px solid var(--gold-400);
}

.reels {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
}
.reel-window {
  position: relative;
  aspect-ratio: 0.86;
  border-radius: 9px;
  overflow: hidden;
  background:
    radial-gradient(circle at 50% 38%, rgba(255, 224, 150, 0.14), transparent 62%),
    linear-gradient(180deg, #251809, #0d0803);
  box-shadow:
    inset 0 0 0 1px rgba(255, 207, 90, 0.16),
    inset 0 0 22px rgba(0, 0, 0, 0.6);
}
.reel-window.spinning {
  animation: reel-blur 0.24s linear infinite;
}
.reel-window.spinning :deep(.gift-animation) {
  opacity: 0;
}
.reel-ghost {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  font-size: 40px;
  filter: blur(3px) drop-shadow(0 6px 10px rgba(0, 0, 0, 0.6));
  animation: ghost-scroll 0.16s linear infinite;
}
@keyframes reel-blur {
  0% {
    filter: blur(0.6px) brightness(1.05);
  }
  50% {
    filter: blur(2.4px) brightness(1.16);
  }
  100% {
    filter: blur(0.6px) brightness(1.05);
  }
}
@keyframes ghost-scroll {
  0% {
    transform: translateY(-8%) scale(1.04);
    opacity: 0.8;
  }
  50% {
    transform: translateY(8%) scale(0.96);
    opacity: 1;
  }
  100% {
    transform: translateY(-8%) scale(1.04);
    opacity: 0.8;
  }
}
.reel-window.hit {
  box-shadow:
    inset 0 0 0 2px var(--gold-400),
    0 0 22px rgba(255, 190, 40, 0.5);
  animation: reel-hit 0.7s cubic-bezier(0.2, 0.9, 0.3, 1.3);
}
@keyframes reel-hit {
  40% {
    transform: scale(1.05);
  }
}
.reel-glass {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: linear-gradient(115deg, rgba(255, 255, 255, 0.14) 0%, transparent 32%, transparent 66%, rgba(255, 255, 255, 0.05) 100%);
  pointer-events: none;
}
.machine-bottom {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding-top: 8px;
  font-size: 7px;
  font-weight: 800;
  letter-spacing: 0.26em;
  color: rgba(255, 224, 150, 0.42);
}
.machine-led {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: rgba(61, 220, 151, 0.25);
}
.machine-led.live {
  background: var(--green);
  box-shadow: 0 0 8px rgba(61, 220, 151, 0.7);
  animation: led-blink 0.5s steps(2) infinite;
}
@keyframes led-blink {
  50% {
    opacity: 0.2;
  }
}

.slot-result {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 10px;
  padding: 9px 12px;
  border-radius: 12px;
  border: 1px solid rgba(255, 207, 90, 0.18);
  background: rgba(255, 207, 90, 0.04);
}
.slot-result.won {
  border-color: rgba(255, 207, 90, 0.45);
  background: linear-gradient(90deg, rgba(255, 207, 90, 0.12), rgba(255, 207, 90, 0.02));
  box-shadow: 0 0 26px rgba(255, 190, 40, 0.14);
}
.slot-result.lost {
  border-color: rgba(255, 255, 255, 0.07);
}
.slot-result > div {
  display: flex;
  flex-direction: column;
  gap: 1px;
}
.slot-result b {
  font-size: 13px;
}
.slot-result-pay {
  align-items: flex-end;
}
.slot-result-pay span {
  font-size: 10px;
  font-weight: 700;
  color: var(--gold-300);
}
.slot-result.won .slot-result-pay b {
  color: var(--gold-200);
  text-shadow: 0 0 16px rgba(255, 190, 40, 0.5);
}
.result-slot-enter-active {
  transition: opacity 0.22s, transform 0.28s cubic-bezier(0.2, 0.9, 0.3, 1.2);
}
.result-slot-enter-from {
  opacity: 0;
  transform: translateY(6px) scale(0.98);
}

.slot-controls {
  padding: 10px 2px 2px;
}
.bet-row {
  display: grid;
  grid-template-columns: 108px 1fr;
  gap: 8px;
}
.stake-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.stake-field > span {
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.stake-field .input {
  height: 50px;
  font-size: 15px;
}
.spin-btn {
  height: 50px;
  font-size: 12px;
}
.spin-icon {
  font-size: 17px;
  line-height: 1;
}
.bet-presets {
  margin-top: 8px;
}
.error-line {
  margin: 8px 2px 0;
  padding: 8px 10px;
  border-radius: 10px;
  border: 1px solid rgba(255, 77, 94, 0.3);
  background: rgba(255, 77, 94, 0.08);
  font-size: 10.5px;
  color: #ffb9be;
}

.symbol-table {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.symbol-row {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 7px 10px;
  border-radius: 12px;
  border: 1px solid rgba(255, 207, 90, 0.07);
  background: linear-gradient(180deg, rgba(31, 21, 10, 0.7), rgba(11, 8, 3, 0.8));
}
.symbol-art {
  width: 30px;
  height: 30px;
  flex: none;
}
.symbol-info {
  display: flex;
  flex-direction: column;
  gap: 1px;
}
.symbol-info b {
  font-size: 11px;
  font-weight: 600;
}
.symbol-info span {
  font-size: 8px;
  color: var(--ink-500);
}
.symbol-pay {
  display: flex;
  margin-left: auto;
  flex-direction: column;
  align-items: flex-end;
  gap: 1px;
}
.symbol-pay b {
  font-size: 12px;
  font-weight: 700;
  color: var(--gold-300);
}
.symbol-pay span {
  font-size: 8px;
  color: var(--ink-500);
}

.pair-note {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: 14px;
}
.pair-note > span {
  padding: 4px 7px;
  border-radius: 7px;
  background: rgba(255, 207, 90, 0.12);
  font-size: 11px;
  font-weight: 800;
  color: var(--gold-200);
  white-space: nowrap;
}
.pair-note p {
  font-size: 9.5px;
  line-height: 1.45;
  color: var(--ink-400);
}

.slot-history li {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 12px;
  font-size: 10px;
}
.slot-history li + li {
  border-top: 1px solid rgba(255, 207, 90, 0.06);
}
.hist-symbols {
  display: flex;
  gap: 2px;
  font-size: 13px;
}
.hist-line {
  overflow: hidden;
  color: var(--ink-400);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.slot-history b {
  margin-left: auto;
  font-variant-numeric: tabular-nums;
  color: var(--ink-500);
}
.slot-history b.win {
  color: var(--green);
}
</style>
