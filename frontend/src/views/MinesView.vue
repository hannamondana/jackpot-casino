<script setup>
import { computed, onBeforeUnmount, reactive, ref } from 'vue'
import GiftAnimation from '@/components/GiftAnimation.vue'
import { gamesApi } from '@/lib/api'
import { useUserStore } from '@/stores/user'
import { formatStars, formatMultiplier } from '@/lib/format'
import { useSound } from '@/lib/sound'

const SIZE = 5
const CELLS = SIZE * SIZE
const MINE_OPTIONS = [1, 2, 3, 5]

const { playWin } = useSound()
const user = useUserStore()

const stake = ref(100)
const minesCount = ref(3)
const phase = ref('idle') // idle | starting | playing | lost | cashed
const roundId = ref('')
const multiplier = ref(1)
const nextMultiplier = ref(0)
const revealedCount = ref(0)
const error = ref('')
const busyCell = ref(-1)
const lastPayout = ref(0)
const lostMultiplier = ref(0)
const flash = ref(false)
const showCrash = ref(false)

let crashTimer = null

const cells = reactive(
  Array.from({ length: CELLS }, (_, index) => ({
    index,
    revealed: false,
    safe: false,
    mine: false,
    loading: false,
  })),
)

const busy = computed(() => phase.value === 'starting' || busyCell.value >= 0)
const potential = computed(() => Math.round(stake.value * multiplier.value * 100) / 100)
const canCashout = computed(
  () => phase.value === 'playing' && revealedCount.value > 0 && busyCell.value < 0 && !user.isBanned,
)
const stateLabel = computed(() => {
  if (phase.value === 'idle') return 'Стол ждёт ставку'
  if (phase.value === 'starting') return 'Расстановка мин'
  if (phase.value === 'playing') return 'Игра идёт'
  if (phase.value === 'cashed') return 'Забрано'
  return 'Мина сработала'
})

function setStake(value) {
  const next = Math.max(1, Math.min(2000, Math.round(Number(value) || 1)))
  stake.value = next
}

function onStakeInput(event) {
  const next = Number(event.target.value)
  if (Number.isFinite(next)) setStake(next)
}

function setMines(value) {
  if (phase.value !== 'idle') return
  minesCount.value = value
}

function resetCells() {
  for (const cell of cells) {
    cell.revealed = false
    cell.safe = false
    cell.mine = false
    cell.loading = false
  }
  busyCell.value = -1
  revealedCount.value = 0
  multiplier.value = 1
  nextMultiplier.value = 0
  lastPayout.value = 0
  lostMultiplier.value = 0
  flash.value = false
  showCrash.value = false
  if (crashTimer) {
    clearTimeout(crashTimer)
    crashTimer = null
  }
}

async function startRound() {
  if (phase.value === 'starting') return
  if (user.balance < stake.value) {
    error.value = 'Недостаточно звёзд для ставки'
    return
  }
  error.value = ''
  resetCells()
  phase.value = 'starting'

  try {
    const response = await gamesApi.mines({
      bet: stake.value,
      mines: minesCount.value,
      client_seed: crypto.randomUUID(),
    })
    user.applyWallet(response)
    roundId.value = response.round_id || ''
    minesCount.value = Number(response.mines_count) || minesCount.value
    multiplier.value = Number(response.multiplier) || 1
    nextMultiplier.value = Number(response.next_multiplier) || 0
    phase.value = 'playing'
  } catch (requestError) {
    phase.value = 'idle'
    error.value = requestError?.message || 'Не удалось начать раунд'
  }
}

function applyMines(list) {
  if (!Array.isArray(list)) return
  for (const index of list) {
    if (cells[index]) {
      cells[index].mine = true
      cells[index].revealed = true
      cells[index].safe = false
    }
  }
}

async function openCell(cell) {
  if (phase.value !== 'playing' || cell.revealed || busyCell.value >= 0) return
  cell.loading = true
  busyCell.value = cell.index
  error.value = ''

  try {
    const response = await gamesApi.minesReveal({ round_id: roundId.value, index: cell.index })
    user.applyWallet(response)
    cell.loading = false

    if (response.safe) {
      cell.safe = true
      cell.revealed = true
      revealedCount.value = Number(response.revealed_count) || revealedCount.value + 1
      multiplier.value = Number(response.multiplier) || multiplier.value
      nextMultiplier.value = Number(response.next_multiplier) || 0
    } else {
      cell.mine = true
      cell.revealed = true
      phase.value = 'lost'
      lostMultiplier.value = multiplier.value
      multiplier.value = 0
      showCrash.value = true
      if (crashTimer) clearTimeout(crashTimer)
      crashTimer = setTimeout(() => {
        showCrash.value = false
      }, 2600)
      if (Array.isArray(response.mines)) applyMines(response.mines)
    }
  } catch (requestError) {
    cell.loading = false
    error.value = requestError?.message || 'Клетка не открылась'
  } finally {
    busyCell.value = -1
  }
}

async function cashOut() {
  if (!canCashout.value) return
  busyCell.value = -2
  error.value = ''
  try {
    const response = await gamesApi.minesCashout({ round_id: roundId.value })
    user.applyWallet(response)
    const payout = Number(response.payout) || 0
    lastPayout.value = payout
    multiplier.value = Number(response.multiplier) || multiplier.value
    playWin()
    phase.value = 'cashed'
    flash.value = true
    if (Array.isArray(response.mines)) applyMines(response.mines)
    setTimeout(() => {
      flash.value = false
    }, 1800)
  } catch (requestError) {
    error.value = requestError?.message || 'Не удалось забрать выигрыш'
  } finally {
    busyCell.value = -1
  }
}

function newRound() {
  phase.value = 'idle'
  roundId.value = ''
  error.value = ''
  resetCells()
}

onBeforeUnmount(() => {
  if (crashTimer) clearTimeout(crashTimer)
})
</script>

<template>
  <div class="page mines-view">
    <header class="view-head">
      <div>
        <p class="eyebrow">Jackpot Casino · стол 04</p>
        <h1 class="page-title">Мины</h1>
        <p class="page-sub">Поле 5×5. Позиции мин считает сервер, множитель растёт с каждой безопасной клеткой.</p>
      </div>
      <div class="head-balance">
        <span class="coin"></span>
        <b>{{ formatStars(user.balance) }}</b>
      </div>
    </header>

    <section class="panel mines-panel">
      <div class="mines-head">
        <div class="mines-mult">
          <span class="mines-mult-value">{{ phase === 'lost' ? '0.00' : multiplier.toFixed(2) }}</span>
          <span class="mines-mult-x">×</span>
        </div>
        <div class="mines-meta">
          <span class="mines-state" :class="phase">{{ stateLabel }}</span>
          <span class="mines-next">
            <template v-if="phase === 'playing' && nextMultiplier">следующая ×{{ nextMultiplier.toFixed(2) }}</template>
            <template v-else-if="phase === 'playing'">открыто {{ revealedCount }} / {{ CELLS - minesCount }}</template>
            <template v-else>мин на поле: {{ minesCount }}</template>
          </span>
        </div>
        <div class="mines-potential">
          <span>К забору</span>
          <b>{{ formatStars(potential) }} ★</b>
        </div>
      </div>

      <div class="grid-frame">
        <div class="grid-5" :class="{ locked: phase !== 'playing' }">
          <button
            v-for="cell in cells"
            :key="cell.index"
            type="button"
            class="cell"
            :class="{
              hidden: !cell.revealed,
              safe: cell.safe,
              mine: cell.mine,
              loading: cell.loading,
              dimmed: phase === 'lost' && cell.revealed && !cell.mine,
              cashed: phase === 'cashed' && cell.safe,
            }"
            :disabled="phase !== 'playing' || cell.revealed"
            :aria-label="cell.revealed ? (cell.mine ? 'Мина' : 'Безопасно') : 'Закрытая клетка'"
            @click="openCell(cell)"
          >
            <span v-if="cell.safe" class="cell-win-art">
              <GiftAnimation name="diamonds-animation-H5_uiRtF" :loop="false" :speed="1.1" eager />
            </span>
            <span v-else-if="cell.mine" class="cell-mark mine" aria-hidden="true"></span>
            <span v-else class="cell-mark hidden" aria-hidden="true"></span>
            <span v-if="cell.loading" class="cell-loading">
              <span class="spinner"></span>
            </span>
          </button>
        </div>

        <transition name="blast">
          <div v-if="phase === 'lost' && showCrash" class="crash-overlay" @click="showCrash = false">
            <div class="crash-art" aria-hidden="true">
              <span class="crash-burst"></span>
              <span class="crash-ray"></span>
            </div>
            <b>ВЗОРВАНО</b>
            <span>Мина на ×{{ lostMultiplier.toFixed(2) }}</span>
          </div>
        </transition>

        <transition name="blast">
          <div v-if="phase === 'lost' && !showCrash" class="blast-banner">
            <b>ВЗОРВАНО</b>
            <span>Выплата сгорела на ×{{ lostMultiplier.toFixed(2) }}</span>
          </div>
        </transition>

        <transition name="blast">
          <div v-if="phase === 'cashed'" class="cash-banner">
            <b>+{{ formatStars(lastPayout) }} ★</b>
            <span>Забрано на {{ formatMultiplier(multiplier) }}</span>
          </div>
        </transition>

        <div v-if="phase === 'starting'" class="loading-veil">
          <div class="veil-inner">
            <span class="spinner"></span>
            <span>Расставляем мины</span>
          </div>
        </div>
      </div>

      <div v-if="error" class="error-line">{{ error }}</div>

      <div class="mines-controls">
        <template v-if="phase === 'playing'">
          <div class="stat-strip">
            <div>
              <span>Ставка</span>
              <b>{{ formatStars(stake) }} ★</b>
            </div>
            <div>
              <span>Открыто</span>
              <b>{{ revealedCount }}</b>
            </div>
            <div>
              <span>Множитель</span>
              <b>{{ formatMultiplier(multiplier) }}</b>
            </div>
          </div>
          <button class="btn btn-gold btn-block cashout" type="button" :disabled="!canCashout" @click="cashOut">
            <span v-if="busyCell === -2" class="spinner-dot"></span>
            <span v-else>Забрать {{ formatStars(potential) }} ★</span>
          </button>
        </template>

        <template v-else-if="phase === 'lost' || phase === 'cashed'">
          <button class="btn btn-gold btn-block" type="button" @click="newRound">Новый раунд</button>
        </template>

        <template v-else>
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
                :disabled="phase === 'starting'"
                @input="onStakeInput"
                @blur="setStake(stake)"
              />
            </label>
            <div class="mine-pick">
              <span>Мины</span>
              <div class="mine-options">
                <button
                  v-for="option in MINE_OPTIONS"
                  :key="option"
                  type="button"
                  :class="{ active: minesCount === option }"
                  @click="setMines(option)"
                >
                  {{ option }}
                </button>
              </div>
            </div>
          </div>
          <button
            class="btn btn-gold btn-block"
            type="button"
            style="margin-top: 10px"
            :disabled="phase === 'starting' || user.balance < stake"
            @click="startRound"
          >
            <span v-if="phase === 'starting'" class="spinner-dot"></span>
            <span>{{ phase === 'starting' ? 'Запрос…' : 'Начать игру' }}</span>
          </button>
        </template>
      </div>
    </section>

    <div class="fair-note panel">
      <span class="fair-icon">◎</span>
      <p>
        Множитель = <b>0.97 × C(25, n) / C(25 − m, n)</b>, где n — открытые клетки, m — мины.
        Позиции мин хранятся на сервере и не покидают его до конца раунда.
      </p>
    </div>

    <div class="legend">
      <span><i class="dot safe"></i> алмаз</span>
      <span><i class="dot mine"></i> мина</span>
      <span><i class="dot block"></i> закрыто</span>
    </div>
  </div>
</template>

<style scoped>
.mines-view {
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
.mines-panel {
  margin-top: 16px;
  padding: 12px;
  border-radius: 22px;
}
.mines-head {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 2px 10px;
}
.mines-mult {
  display: flex;
  align-items: baseline;
  color: var(--gold-200);
  text-shadow: 0 0 20px rgba(255, 180, 30, 0.4);
}
.mines-mult-value {
  font-size: 34px;
  font-weight: 700;
  line-height: 1;
  letter-spacing: -0.04em;
  font-variant-numeric: tabular-nums;
}
.mines-mult-x {
  font-size: 17px;
  font-weight: 700;
  color: var(--ink-400);
}
.mines-meta {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
}
.mines-state {
  font-size: 9.5px;
  font-weight: 700;
  color: var(--ink-300);
}
.mines-state.playing {
  color: var(--gold-300);
}
.mines-state.lost {
  color: #ff8b93;
}
.mines-state.cashed {
  color: var(--green);
}
.mines-next {
  font-size: 8px;
  color: var(--ink-500);
}
.mines-potential {
  display: flex;
  margin-left: auto;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
}
.mines-potential span {
  font-size: 8px;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.mines-potential b {
  font-size: 14px;
  font-variant-numeric: tabular-nums;
  color: var(--gold-200);
}

.grid-frame {
  position: relative;
  padding: 8px;
  border-radius: 16px;
  background:
    radial-gradient(90% 70% at 50% 0%, rgba(255, 170, 30, 0.06), transparent 66%),
    #0a0703;
  box-shadow: inset 0 0 0 1px rgba(255, 207, 90, 0.09);
}
.grid-5 {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 6px;
}
.grid-5.locked .cell.hidden {
  opacity: 0.92;
}
.cell {
  position: relative;
  aspect-ratio: 1;
  display: grid;
  place-items: center;
  border-radius: 11px;
  border: 1px solid rgba(255, 207, 90, 0.1);
  background:
    radial-gradient(circle at 50% 30%, rgba(255, 255, 255, 0.06), transparent 64%),
    linear-gradient(180deg, #241809, #0e0904);
  overflow: hidden;
  transition: transform 0.14s, border-color 0.2s, box-shadow 0.2s;
}
.cell:not(:disabled):hover {
  transform: translateY(-2px);
  border-color: rgba(255, 207, 90, 0.42);
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.45);
}
.cell:not(:disabled):active {
  transform: translateY(0) scale(0.96);
}
.cell.safe {
  border-color: rgba(61, 220, 151, 0.55);
  box-shadow:
    inset 0 0 20px rgba(61, 220, 151, 0.18),
    0 0 16px rgba(61, 220, 151, 0.12);
}
.cell.mine {
  border-color: rgba(255, 77, 94, 0.65);
  box-shadow:
    inset 0 0 20px rgba(255, 77, 94, 0.24),
    0 0 18px rgba(255, 77, 94, 0.22);
  animation: mine-hit 0.55s cubic-bezier(0.2, 0.9, 0.3, 1.2);
}
@keyframes mine-hit {
  0% {
    transform: scale(0.9);
  }
  45% {
    transform: scale(1.1) rotate(2deg);
  }
  100% {
    transform: scale(1);
  }
}
.cell.cashed {
  border-color: rgba(255, 207, 90, 0.45);
}
.cell.dimmed {
  opacity: 0.45;
}
.cell.loading {
  border-color: rgba(255, 207, 90, 0.45);
}
.cell-win-art {
  position: absolute;
  inset: 8%;
}
.cell-mark {
  position: absolute;
  inset: 22%;
  display: block;
  pointer-events: none;
}
.cell-mark.hidden {
  border-radius: 7px;
  border: 1px solid rgba(255, 207, 90, 0.12);
  background: linear-gradient(160deg, #3b2a14, #1a1108);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.05),
    inset 0 -5px 10px rgba(0, 0, 0, 0.35);
}
.cell-mark.safe {
  inset: 30%;
  border-radius: 3px;
  transform: rotate(45deg);
  background: linear-gradient(140deg, #d8fff0, #3ddc97 42%, #0b7a4c);
  box-shadow: 0 0 16px rgba(61, 220, 151, 0.6);
}
.cell-mark.mine {
  inset: 28%;
  border-radius: 50%;
  background: radial-gradient(circle at 36% 30%, #ff9aa0, #d31d33 48%, #590010 100%);
  box-shadow: 0 0 16px rgba(255, 45, 70, 0.6);
}
.cell-mark.mine::before,
.cell-mark.mine::after {
  content: '';
  position: absolute;
  left: 22%;
  right: 22%;
  top: 47%;
  height: 2px;
  border-radius: 2px;
  background: #fff;
  opacity: 0.85;
}
.cell-mark.mine::before {
  transform: rotate(45deg);
}
.cell-mark.mine::after {
  transform: rotate(-45deg);
}
.cell-loading {
  position: absolute;
  inset: 0;
  z-index: 4;
  display: grid;
  place-items: center;
  background: rgba(6, 4, 2, 0.72);
}
.cell-loading .spinner {
  width: 20px;
  height: 20px;
  border-width: 2px;
}

.crash-overlay {
  position: absolute;
  inset: 8px;
  z-index: 20;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  border-radius: 12px;
  background:
    radial-gradient(60% 60% at 50% 44%, rgba(255, 60, 50, 0.32), transparent 72%),
    rgba(9, 3, 2, 0.86);
  backdrop-filter: blur(3px);
  -webkit-backdrop-filter: blur(3px);
  cursor: pointer;
  overflow: hidden;
}
.crash-art {
  position: relative;
  width: 168px;
  height: 168px;
  filter: drop-shadow(0 0 26px rgba(255, 80, 40, 0.6));
}
.crash-burst {
  position: absolute;
  inset: 18%;
  border-radius: 50%;
  background: radial-gradient(circle, #fff3b0 0%, #ff9a2a 28%, #ff2e3e 55%, transparent 74%);
  box-shadow: 0 0 52px rgba(255, 70, 40, 0.85);
  animation: blast-pop 0.6s cubic-bezier(0.2, 0.9, 0.3, 1.2) both;
}
.crash-ray {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background: repeating-conic-gradient(from 0deg, rgba(255, 90, 50, 0.34) 0deg 9deg, transparent 9deg 20deg);
  mask-image: radial-gradient(circle, #000 18%, transparent 68%);
  -webkit-mask-image: radial-gradient(circle, #000 18%, transparent 68%);
  animation: crash-spin 14s linear infinite;
}
@keyframes blast-pop {
  0% {
    opacity: 0;
    transform: scale(0.4);
  }
  100% {
    opacity: 1;
    transform: scale(1);
  }
}
@keyframes crash-spin {
  to {
    transform: rotate(360deg);
  }
}
.crash-overlay b {
  font-size: 23px;
  font-weight: 800;
  letter-spacing: 0.18em;
  color: #ff9aa0;
  text-shadow:
    0 2px 0 #6b0a12,
    0 0 22px rgba(255, 60, 80, 0.9);
}
.crash-overlay span {
  font-size: 9px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: rgba(255, 190, 185, 0.8);
}

.blast-banner,
.cash-banner {
  position: absolute;
  left: 50%;
  top: 50%;
  z-index: 14;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  width: 82%;
  padding: 10px 14px;
  border-radius: 14px;
  transform: translate(-50%, -50%);
  text-align: center;
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
  pointer-events: none;
}
.blast-banner {
  border: 1px solid rgba(255, 77, 94, 0.55);
  background: rgba(58, 5, 12, 0.86);
  box-shadow: 0 0 40px rgba(255, 40, 60, 0.35);
}
.blast-banner b {
  font-size: 20px;
  font-weight: 800;
  letter-spacing: 0.18em;
  color: #ff9aa0;
  text-shadow: 0 0 18px rgba(255, 60, 80, 0.8);
}
.cash-banner {
  border: 1px solid rgba(255, 207, 90, 0.5);
  background: rgba(40, 27, 6, 0.88);
  box-shadow: 0 0 40px rgba(255, 170, 30, 0.3);
}
.cash-banner b {
  font-size: 24px;
  font-weight: 800;
  color: var(--gold-200);
  text-shadow: 0 0 18px rgba(255, 190, 40, 0.7);
}
.blast-banner span,
.cash-banner span {
  font-size: 9px;
  font-weight: 600;
  color: var(--ink-300);
}
.blast-enter-active,
.blast-leave-active {
  transition: opacity 0.2s, transform 0.28s cubic-bezier(0.2, 0.9, 0.3, 1.3);
}
.blast-enter-from,
.blast-leave-to {
  opacity: 0;
  transform: translate(-50%, -50%) scale(0.85);
}

.mines-controls {
  padding: 10px 2px 2px;
}
.bet-row {
  display: grid;
  grid-template-columns: 108px 1fr;
  gap: 10px;
  align-items: end;
}
.stake-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.stake-field > span,
.mine-pick > span {
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.stake-field .input {
  height: 44px;
  font-size: 15px;
}
.mine-pick {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.mine-options {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 5px;
}
.mine-options button {
  height: 44px;
  border-radius: 11px;
  border: 1px solid rgba(255, 207, 90, 0.14);
  background: rgba(255, 207, 90, 0.04);
  font-size: 12px;
  font-weight: 700;
  color: var(--ink-300);
  transition: all 0.16s;
}
.mine-options button.active {
  border-color: var(--gold-400);
  background: rgba(255, 207, 90, 0.14);
  color: var(--gold-200);
  box-shadow: 0 0 14px rgba(255, 190, 40, 0.18);
}
.stat-strip {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 1px;
  margin-bottom: 10px;
  border-radius: 12px;
  overflow: hidden;
  background: rgba(255, 207, 90, 0.08);
}
.stat-strip > div {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 8px 10px;
  background: rgba(8, 6, 3, 0.82);
}
.stat-strip span {
  font-size: 8px;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.stat-strip b {
  font-size: 13px;
  font-variant-numeric: tabular-nums;
  color: var(--ink-200);
}
.cashout {
  height: 52px;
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

.fair-note {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin-top: 12px;
  padding: 11px 12px;
  border-radius: 14px;
}
.fair-icon {
  font-size: 15px;
  color: var(--gold-400);
  line-height: 1;
}
.fair-note p {
  font-size: 9.5px;
  line-height: 1.5;
  color: var(--ink-400);
}
.fair-note b {
  color: var(--ink-200);
  font-weight: 600;
}
.legend {
  display: flex;
  gap: 14px;
  margin: 12px 4px 0;
  font-size: 9px;
  color: var(--ink-500);
}
.legend span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.dot {
  width: 7px;
  height: 7px;
  border-radius: 2px;
}
.dot.safe {
  background: var(--green);
  box-shadow: 0 0 6px rgba(61, 220, 151, 0.6);
}
.dot.mine {
  background: var(--red);
  box-shadow: 0 0 6px rgba(255, 77, 94, 0.6);
}
.dot.block {
  background: #4a3820;
}
</style>
