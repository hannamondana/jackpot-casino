<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { gamesApi } from '@/lib/api'
import { useUserStore } from '@/stores/user'
import { formatStars } from '@/lib/format'
import { useSound } from '@/lib/sound'

const ROWS = 12
const STEP = 6.6 // percent of board width between adjacent ball columns
const ROW_TOP = 11
const ROW_GAP = 5.15
const SLOT_Y = 81.5
const DROP_MS = 2700

const MULTIPLIERS = [10, 3, 1.6, 1.4, 1.1, 1, 0.5, 1, 1.1, 1.4, 1.6, 3, 10]

const { playWin } = useSound()
const user = useUserStore()

const stake = ref(Math.max(1, Math.min(2000, 100)))
const loading = ref(false)
const dropping = ref(false)
const error = ref('')
const landedSlot = ref(-1)
const lastResult = ref(null)
const history = ref([1.6, 0.5, 3, 1.1, 10])
const ballPos = ref({ x: 50, y: 2.5 })
const boardRef = ref(null)

let raf = null
let dropStart = 0
let trajectory = []

const busy = computed(() => loading.value || dropping.value)
const canDrop = computed(() => !busy.value && !user.isBanned && user.balance >= stake.value)

const pegs = computed(() => {
  const rows = []
  for (let row = 0; row < ROWS; row += 1) {
    const count = row + 3
    const y = ROW_TOP + row * ROW_GAP
    const dots = []
    for (let index = 0; index < count; index += 1) {
      const x = 50 + (index - (count - 1) / 2) * STEP
      dots.push({ x, y })
    }
    rows.push({ y, dots })
  }
  return rows
})

const slots = computed(() =>
  MULTIPLIERS.map((value, index) => ({
    value,
    index,
    x: 50 + (index - (ROWS / 2)) * STEP,
    hot: value >= 3,
    cold: value <= 0.5,
  })),
)

function setStake(value) {
  const next = Math.max(1, Math.min(2000, Math.round(Number(value) || 1)))
  stake.value = next
}

function onStakeInput(event) {
  const next = Number(event.target.value)
  if (Number.isFinite(next)) setStake(next)
}

function buildTrajectory(path, slotIndex) {
  const points = [{ x: 50, y: 2.5 }]
  let rights = 0
  for (let index = 0; index < path.length; index += 1) {
    if (path[index]) rights += 1
    const x = 50 + (2 * rights - (index + 1)) * (STEP / 2)
    const y = ROW_TOP + index * ROW_GAP + 1.35
    points.push({ x, y })
  }
  points.push({ x: 50 + (slotIndex - ROWS / 2) * STEP, y: SLOT_Y })
  return points
}

function stopAnimation() {
  if (raf) cancelAnimationFrame(raf)
  raf = null
}

function animateDrop() {
  if (!trajectory.length) return
  dropStart = performance.now()
  const segments = trajectory.length - 1

  const frame = (now) => {
    const t = Math.max(0, Math.min(1, (now - dropStart) / DROP_MS))
    const scaled = t * segments
    const index = Math.max(0, Math.min(segments - 1, Math.floor(scaled)))
    const local = scaled - index
    const from = trajectory[index]
    const to = trajectory[index + 1]
    const eased = local * local * (3 - 2 * local)
    const arc = Math.sin(Math.PI * local) * 1.25

    ballPos.value = {
      x: from.x + (to.x - from.x) * eased,
      y: from.y + (to.y - from.y) * local + arc,
    }

    if (t < 1) {
      raf = requestAnimationFrame(frame)
    } else {
      ballPos.value = { x: trajectory[segments].x, y: SLOT_Y }
      dropping.value = false
      landedSlot.value = lastResult.value?.slot_index ?? -1
      if (lastResult.value) {
        const payout = Number(lastResult.value.payout) || 0
        if (payout > 0) playWin()
        history.value = [Number(lastResult.value.multiplier) || 0, ...history.value].slice(0, 8)
      }
    }
  }

  raf = requestAnimationFrame(frame)
}

async function dropBall() {
  if (busy.value) return
  if (user.balance < stake.value) {
    error.value = 'Недостаточно звёзд для ставки'
    return
  }
  error.value = ''
  lastResult.value = null
  landedSlot.value = -1
  loading.value = true

  try {
    const response = await gamesApi.plinko({ bet: stake.value, rows: ROWS })
    user.applyWallet(response)
    const path = Array.isArray(response.path) ? response.path.map((value) => (value ? 1 : 0)) : []
    const slotIndex = Number.isInteger(response.slot_index)
      ? response.slot_index
      : path.reduce((sum, value) => sum + value, 0)
    lastResult.value = { ...response, slot_index: slotIndex }
    loading.value = false
    dropping.value = true
    trajectory = buildTrajectory(path, slotIndex)
    animateDrop()
  } catch (requestError) {
    loading.value = false
    dropping.value = false
    error.value = requestError?.message || 'Не удалось бросить шарик'
  }
}

function resetBall() {
  if (dropping.value) return
  ballPos.value = { x: 50, y: 2.5 }
  landedSlot.value = -1
  lastResult.value = null
}

onBeforeUnmount(stopAnimation)
</script>

<template>
  <div class="page plinko-view">
    <header class="view-head">
      <div>
        <p class="eyebrow">Jackpot Casino · стол 03</p>
        <h1 class="page-title">Плинко</h1>
        <p class="page-sub">12 рядов колышков, 13 лунок. Путь задаёт сервер, шарик его отыгрывает.</p>
      </div>
      <div class="head-balance">
        <span class="coin"></span>
        <b>{{ formatStars(user.balance) }}</b>
      </div>
    </header>

    <section class="panel board-panel">
      <div ref="boardRef" class="board" :class="{ active: dropping }">
        <div class="board-grid" aria-hidden="true">
          <div v-for="(row, index) in pegs" :key="index" class="peg-row" :style="{ top: `${row.y}%` }">
            <span
              v-for="(peg, pegIndex) in row.dots"
              :key="pegIndex"
              class="peg"
              :style="{ left: `${peg.x}%` }"
            ></span>
          </div>
        </div>

        <div class="slot-line" aria-hidden="true"></div>

        <button
          v-for="slot in slots"
          :key="slot.index"
          type="button"
          class="slot"
          :class="{
            hot: slot.hot,
            cold: slot.cold,
            landed: landedSlot === slot.index,
          }"
          :style="{ left: `${slot.x}%`, width: `calc(${STEP}% - 3px)` }"
          disabled
          tabindex="-1"
        >
          {{ slot.value }}
        </button>

        <div
          class="ball"
          :class="{ dropping, landed: landedSlot >= 0 && !dropping }"
          :style="{ left: `${ballPos.x}%`, top: `${ballPos.y}%` }"
        >
          <span class="ball-core"></span>
          <span class="ball-trail" aria-hidden="true"></span>
        </div>

        <div class="board-vignette" aria-hidden="true"></div>

        <div v-if="loading" class="loading-veil">
          <div class="veil-inner">
            <span class="spinner"></span>
            <span>Сервер бросает</span>
          </div>
        </div>

        <transition name="float">
          <div v-if="lastResult && !dropping && landedSlot >= 0" class="landing-tag">
            <b>{{ Number(lastResult.multiplier).toFixed(2) }}×</b>
            <span>+{{ formatStars(lastResult.payout) }}</span>
          </div>
        </transition>
      </div>

      <div v-if="error" class="error-line">{{ error }}</div>

      <div class="board-controls">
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
          <button class="btn btn-gold action-btn" type="button" :disabled="!canDrop" @click="dropBall">
            <span v-if="busy" class="spinner-dot"></span>
            <span>{{ dropping ? 'Падает…' : loading ? 'Запрос…' : 'Бросить шарик' }}</span>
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
      <h2>История падений</h2>
      <span>12 рядов · RTP 99%</span>
    </div>

    <div class="history-row panel">
      <b
        v-for="(item, index) in history"
        :key="`${item}-${index}`"
        :class="{ hot: item >= 3, cold: item <= 0.5 }"
      >
        {{ Number(item).toFixed(2) }}×
      </b>
    </div>

    <div class="payline">
      <div class="payhead">
        <span>Таблица выплат</span>
        <small>множитель × ставка</small>
      </div>
      <div class="paychips">
        <span v-for="value in MULTIPLIERS" :key="value" :class="{ hot: value >= 3, cold: value <= 0.5 }">
          {{ value }}×
        </span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.plinko-view {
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

.board-panel {
  margin-top: 16px;
  padding: 10px;
  border-radius: 22px;
}
.board {
  position: relative;
  height: 420px;
  border-radius: 16px;
  overflow: hidden;
  background:
    radial-gradient(70% 55% at 50% 104%, rgba(255, 175, 40, 0.22), transparent 64%),
    radial-gradient(80% 60% at 50% -10%, rgba(255, 207, 90, 0.12), transparent 60%),
    linear-gradient(180deg, #150e06 0%, #0b0703 60%, #060402 100%);
  box-shadow:
    inset 0 0 0 1px rgba(255, 207, 90, 0.1),
    inset 0 0 60px rgba(0, 0, 0, 0.6);
}
.board-grid {
  position: absolute;
  inset: 0;
  display: grid;
  grid-template-rows: repeat(12, 1fr);
  pointer-events: none;
}
.peg-row {
  position: absolute;
  left: 0;
  right: 0;
  height: 0;
}
.peg {
  position: absolute;
  width: 5px;
  height: 5px;
  margin: -2.5px 0 0 -2.5px;
  border-radius: 50%;
  background: radial-gradient(circle at 35% 30%, #fff6d4, #ffd76b 45%, #b8720a 100%);
  box-shadow:
    0 0 6px rgba(255, 190, 40, 0.55),
    0 0 0 1px rgba(80, 45, 0, 0.5);
}
.board.active .peg {
  animation: peg-pulse 1.6s ease-in-out infinite;
}
.board.active .peg-row:nth-child(2n) .peg {
  animation-delay: 0.2s;
}
@keyframes peg-pulse {
  50% {
    box-shadow:
      0 0 9px rgba(255, 210, 90, 0.85),
      0 0 0 1px rgba(80, 45, 0, 0.5);
  }
}

.slot-line {
  position: absolute;
  left: 7%;
  right: 7%;
  top: 78.2%;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(255, 207, 90, 0.35), transparent);
}
.slot {
  position: absolute;
  bottom: 3.5%;
  height: 12.5%;
  transform: translateX(-50%);
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 7px;
  border: 1px solid rgba(255, 207, 90, 0.14);
  background: linear-gradient(180deg, rgba(56, 38, 15, 0.9), rgba(13, 9, 4, 0.95));
  font-size: 7.5px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  color: var(--ink-300);
  pointer-events: none;
  transition: box-shadow 0.2s, background 0.2s, color 0.2s;
}
.slot.hot {
  color: var(--gold-300);
  border-color: rgba(255, 207, 90, 0.32);
  background: linear-gradient(180deg, rgba(94, 62, 17, 0.95), rgba(30, 19, 5, 0.95));
}
.slot.cold {
  color: #ff9aa0;
  border-color: rgba(255, 77, 94, 0.24);
}
.slot.landed {
  color: #1a1002;
  background: linear-gradient(180deg, #ffe9a3, #ffcf5a 55%, #f4a10d);
  box-shadow:
    0 0 18px rgba(255, 190, 40, 0.7),
    inset 0 1px 0 rgba(255, 255, 255, 0.6);
  animation: slot-hit 0.55s cubic-bezier(0.2, 0.9, 0.3, 1.3) both;
}
@keyframes slot-hit {
  0% {
    transform: translateX(-50%) scale(1);
  }
  40% {
    transform: translateX(-50%) scale(1.22);
  }
  100% {
    transform: translateX(-50%) scale(1);
  }
}

.ball {
  position: absolute;
  z-index: 8;
  width: 16px;
  height: 16px;
  margin: -8px 0 0 -8px;
  border-radius: 50%;
  transition: filter 0.2s;
  filter: drop-shadow(0 0 9px rgba(255, 190, 40, 0.85));
}
.ball-core {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background: radial-gradient(circle at 32% 28%, #fffdf0, #ffe08a 42%, #f4a10d 78%, #a65c00 100%);
  box-shadow:
    inset 0 -2px 3px rgba(120, 60, 0, 0.5),
    inset 0 1px 1px rgba(255, 255, 255, 0.8);
}
.ball-trail {
  position: absolute;
  left: 50%;
  top: 50%;
  width: 5px;
  height: 26px;
  border-radius: 50%;
  background: linear-gradient(180deg, rgba(255, 207, 90, 0.5), transparent);
  transform: translate(-50%, -100%);
  opacity: 0.55;
  filter: blur(2px);
}
.ball.dropping .ball-trail {
  opacity: 1;
}
.ball.landed {
  animation: ball-pop 0.45s ease-out;
}
@keyframes ball-pop {
  40% {
    transform: scale(1.35);
  }
}

.board-vignette {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background:
    radial-gradient(70% 90% at 50% 50%, transparent 55%, rgba(4, 2, 1, 0.5)),
    repeating-linear-gradient(0deg, rgba(255, 255, 255, 0.014) 0 1px, transparent 1px 4px);
}

.landing-tag {
  position: absolute;
  left: 50%;
  top: 36%;
  z-index: 12;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
  transform: translateX(-50%);
  pointer-events: none;
  text-shadow: 0 2px 0 #6b3d00, 0 0 22px rgba(255, 190, 40, 0.7);
}
.landing-tag b {
  font-size: 30px;
  font-weight: 800;
  color: var(--gold-200);
}
.landing-tag span {
  font-size: 12px;
  font-weight: 700;
  color: var(--green);
}
.float-enter-active {
  transition: opacity 0.2s, transform 0.3s cubic-bezier(0.2, 0.9, 0.3, 1.2);
}
.float-enter-from {
  opacity: 0;
  transform: translateX(-50%) translateY(14px) scale(0.8);
}

.board-controls {
  padding: 10px 4px 2px;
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
.action-btn {
  align-self: end;
  height: 50px;
}
.bet-presets {
  margin-top: 8px;
}
.error-line {
  margin: 4px 4px 6px;
  padding: 8px 10px;
  border-radius: 10px;
  border: 1px solid rgba(255, 77, 94, 0.3);
  background: rgba(255, 77, 94, 0.08);
  font-size: 10.5px;
  color: #ffb9be;
}

.history-row {
  display: flex;
  gap: 5px;
  padding: 9px 10px;
  overflow: hidden;
  border-radius: 14px;
}
.history-row b {
  padding: 3px 7px;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.04);
  font-size: 9px;
  font-variant-numeric: tabular-nums;
  color: var(--ink-300);
  white-space: nowrap;
}
.history-row b.hot {
  color: var(--gold-300);
  background: rgba(255, 207, 90, 0.09);
}
.history-row b.cold {
  color: #ff8b93;
  background: rgba(255, 77, 94, 0.08);
}

.payline {
  margin-top: 14px;
  padding: 12px;
  border-radius: 16px;
  border: 1px solid rgba(255, 207, 90, 0.08);
  background: rgba(255, 255, 255, 0.02);
}
.payhead {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}
.payhead span {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--ink-400);
}
.payhead small {
  font-size: 8px;
  color: var(--ink-500);
}
.paychips {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 8px;
}
.paychips span {
  padding: 3px 7px;
  border-radius: 6px;
  border: 1px solid rgba(255, 255, 255, 0.06);
  background: rgba(255, 255, 255, 0.03);
  font-size: 9px;
  font-variant-numeric: tabular-nums;
  color: var(--ink-300);
}
.paychips span.hot {
  color: var(--gold-300);
  border-color: rgba(255, 207, 90, 0.22);
}
.paychips span.cold {
  color: #ff8b93;
  border-color: rgba(255, 77, 94, 0.2);
}

@media (max-width: 380px) {
  .board {
    height: 372px;
  }
  .slot {
    font-size: 6.5px;
  }
}
</style>
