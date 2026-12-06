<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import GiftAnimation from '@/components/GiftAnimation.vue'
import { gamesApi } from '@/lib/api'
import { useUserStore } from '@/stores/user'
import { formatStars } from '@/lib/format'
import { useSound } from '@/lib/sound'

const GROWTH = 0.16
const MAX_MULTIPLIER = 250

const { playWin } = useSound()
const user = useUserStore()

const stake = ref(100)
const phase = ref('idle') // idle | loading | running | cashed | crashed
const multiplier = ref(1)
const elapsed = ref(0)
const crashPoint = ref(0)
const roundId = ref('')
const busy = ref(false)
const error = ref('')
const history = ref([1.24, 3.87, 1.02, 8.4, 2.15])
const showCrash = ref(false)

const canvasRef = ref(null)
const chartWrap = ref(null)
const rider = ref({ x: 50, y: 88, visible: false })

const RIDER_ART = 'bunny-anim-d6GrZl2p'

let raf = null
let startTs = 0
let crashTimer = null
let pollTimer = null
let pollBusy = false
let resizeObserver = null
let points = []

const running = computed(() => phase.value === 'running')
const canStart = computed(() => !busy.value && (phase.value === 'idle' || phase.value === 'cashed' || phase.value === 'crashed'))
const potential = computed(() => Math.round(stake.value * multiplier.value * 100) / 100)
const displayMultiplier = computed(() => {
  if (phase.value === 'crashed') return crashPoint.value
  if (phase.value === 'cashed') return multiplier.value
  if (phase.value === 'idle') return 1
  return multiplier.value
})
const statusLine = computed(() => {
  if (phase.value === 'idle') return 'График ждёт ставку'
  if (phase.value === 'loading') return 'Сервер считает точку взрыва'
  if (phase.value === 'running') return 'Раунд идёт — забирайте до взрыва'
  if (phase.value === 'cashed') return 'Ставка забрана'
  return 'Раунд сгорел'
})

function setStake(value) {
  const next = Math.max(1, Math.min(2000, Math.round(Number(value) || 1)))
  stake.value = next
}

function onStakeInput(event) {
  const next = Number(event.target.value)
  if (Number.isFinite(next)) setStake(next)
}

function niceTicks(max) {
  const steps = [0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000]
  const ticks = []
  for (const step of steps) {
    const count = Math.floor((max - 1) / step)
    if (count <= 5) {
      for (let value = 1 + step; value < max; value += step) {
        ticks.push(Math.round(value * 100) / 100)
      }
      return ticks
    }
  }
  return ticks
}

function paint() {
  const canvas = canvasRef.value
  if (!canvas) return
  const rect = canvas.getBoundingClientRect()
  if (!rect.width || !rect.height) return
  const dpr = Math.min(2, window.devicePixelRatio || 1)
  if (canvas.width !== Math.round(rect.width * dpr) || canvas.height !== Math.round(rect.height * dpr)) {
    canvas.width = Math.round(rect.width * dpr)
    canvas.height = Math.round(rect.height * dpr)
  }
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  const w = rect.width
  const h = rect.height
  ctx.clearRect(0, 0, w, h)

  const padL = 34
  const padR = 12
  const padT = 14
  const padB = 22
  const plotW = w - padL - padR
  const plotH = h - padT - padB
  const crashed = phase.value === 'crashed'
  const current = phase.value === 'idle' ? 1 : displayMultiplier.value
  const tMax = Math.max(6, elapsed.value * 1.18)
  const mMax = Math.max(2, Math.min(MAX_MULTIPLIER, current * 1.25))

  const bg = ctx.createLinearGradient(0, padT, 0, padT + plotH)
  bg.addColorStop(0, 'rgba(43, 28, 11, 0.5)')
  bg.addColorStop(1, 'rgba(8, 5, 2, 0.15)')
  ctx.fillStyle = bg
  ctx.fillRect(padL, padT, plotW, plotH)

  ctx.font = "500 9px 'SF Pro Display', system-ui, sans-serif"
  ctx.textAlign = 'right'
  ctx.textBaseline = 'middle'
  ctx.lineWidth = 1

  for (const tick of niceTicks(mMax)) {
    const y = padT + plotH * (1 - (tick - 1) / (mMax - 1))
    ctx.strokeStyle = 'rgba(255, 220, 150, 0.07)'
    ctx.beginPath()
    ctx.moveTo(padL, y)
    ctx.lineTo(padL + plotW, y)
    ctx.stroke()
    ctx.fillStyle = 'rgba(255, 226, 166, 0.36)'
    ctx.fillText(`${tick}×`, padL - 6, y)
  }

  const xSegments = 4
  ctx.textAlign = 'center'
  ctx.textBaseline = 'top'
  for (let i = 0; i <= xSegments; i += 1) {
    const x = padL + (plotW * i) / xSegments
    ctx.strokeStyle = 'rgba(255, 220, 150, 0.05)'
    ctx.beginPath()
    ctx.moveTo(x, padT)
    ctx.lineTo(x, padT + plotH)
    ctx.stroke()
    if (phase.value === 'running' || phase.value === 'crashed' || phase.value === 'cashed') {
      ctx.fillStyle = 'rgba(255, 226, 166, 0.28)'
      ctx.fillText(`${((tMax * i) / xSegments).toFixed(0)}с`, x, padT + plotH + 6)
    }
  }

  ctx.strokeStyle = 'rgba(255, 207, 90, 0.22)'
  ctx.beginPath()
  ctx.moveTo(padL, padT + plotH)
  ctx.lineTo(padL + plotW, padT + plotH)
  ctx.stroke()

  const toX = (time) => padL + plotW * Math.min(1, time / tMax)
  const toY = (value) => padT + plotH * (1 - (Math.min(value, mMax) - 1) / (mMax - 1))

  if (points.length === 0) {
    rider.value = { x: 50, y: 88, visible: false }
    ctx.strokeStyle = 'rgba(255, 207, 90, 0.16)'
    ctx.setLineDash([4, 5])
    ctx.beginPath()
    ctx.moveTo(padL, toY(1))
    ctx.bezierCurveTo(padL + plotW * 0.2, toY(1), padL + plotW * 0.34, toY(1.5), padL + plotW * 0.52, toY(1.2))
    ctx.stroke()
    ctx.setLineDash([])
    ctx.fillStyle = 'rgba(255, 226, 166, 0.3)'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText('Ставка → график растёт → забирайте', padL + plotW / 2, padT + plotH / 2)
    return
  }

  const gradient = ctx.createLinearGradient(padL, padT, padL + plotW, padT + plotH)
  if (crashed) {
    gradient.addColorStop(0, '#ffb36a')
    gradient.addColorStop(0.5, '#ff6a4d')
    gradient.addColorStop(1, '#ff2e3e')
  } else {
    gradient.addColorStop(0, '#fff0b8')
    gradient.addColorStop(0.45, '#ffcf5a')
    gradient.addColorStop(1, '#f4a10d')
  }

  ctx.beginPath()
  points.forEach((point, index) => {
    const x = toX(point.t)
    const y = toY(point.m)
    if (index === 0) ctx.moveTo(x, y)
    else ctx.lineTo(x, y)
  })
  const last = points[points.length - 1]
  const lastX = toX(last.t)
  const lastY = toY(last.m)

  ctx.lineWidth = 2.4
  ctx.lineJoin = 'round'
  ctx.strokeStyle = gradient
  ctx.shadowColor = crashed ? 'rgba(255, 60, 60, 0.7)' : 'rgba(255, 180, 30, 0.6)'
  ctx.shadowBlur = 14
  ctx.stroke()
  ctx.shadowBlur = 0

  ctx.lineTo(lastX, padT + plotH)
  ctx.lineTo(toX(points[0].t), padT + plotH)
  ctx.closePath()
  const fill = ctx.createLinearGradient(0, padT, 0, padT + plotH)
  if (crashed) {
    fill.addColorStop(0, 'rgba(255, 60, 70, 0.28)')
    fill.addColorStop(1, 'rgba(255, 60, 70, 0)')
  } else {
    fill.addColorStop(0, 'rgba(255, 190, 40, 0.26)')
    fill.addColorStop(1, 'rgba(255, 190, 40, 0)')
  }
  ctx.fillStyle = fill
  ctx.fill()

  ctx.beginPath()
  ctx.arc(lastX, lastY, 4.5, 0, Math.PI * 2)
  ctx.fillStyle = crashed ? '#ff4d5e' : '#ffe9a3'
  ctx.shadowColor = crashed ? '#ff2e3e' : '#ffcf5a'
  ctx.shadowBlur = 18
  ctx.fill()
  ctx.shadowBlur = 0

  rider.value = {
    x: (lastX / w) * 100,
    y: (lastY / h) * 100,
    visible: true,
  }

  if (crashed) {
    ctx.beginPath()
    ctx.arc(lastX, lastY, 10, 0, Math.PI * 2)
    ctx.strokeStyle = 'rgba(255, 77, 94, 0.55)'
    ctx.lineWidth = 1.5
    ctx.stroke()
  }
}

function stopLoop() {
  if (raf) cancelAnimationFrame(raf)
  raf = null
}

function tick() {
  if (phase.value !== 'running') return
  const t = (performance.now() - startTs) / 1000
  // The crash point is unknown to the client: the loop only animates, the server decides via polling.
  const m = Math.min(Math.exp(GROWTH * t), MAX_MULTIPLIER)
  elapsed.value = t
  multiplier.value = m
  points.push({ t, m })
  if (points.length > 2400) points.splice(0, points.length - 2400)
  paint()
  raf = requestAnimationFrame(tick)
}

function stopPolling() {
  if (pollTimer) clearInterval(pollTimer)
  pollTimer = null
  pollBusy = false
}

function startPolling() {
  stopPolling()
  const id = roundId.value
  pollTimer = setInterval(async () => {
    if (pollBusy || phase.value !== 'running' || roundId.value !== id) return
    pollBusy = true
    try {
      const state = await gamesApi.crashState(id)
      if (phase.value !== 'running' || roundId.value !== id) return
      if (state.status === 'crashed') {
        crashPoint.value = Math.max(1, Number(state.crash_point) || 1)
        finishCrash()
      } else if (state.status === 'cashed') {
        stopLoop()
        stopPolling()
        phase.value = 'cashed'
      } else if (state.status === 'running') {
        const serverMultiplier = Number(state.multiplier)
        if (serverMultiplier >= 1) startTs = performance.now() - (Math.log(serverMultiplier) / GROWTH) * 1000
      }
    } catch (requestError) {
      if (requestError?.status === 404) {
        stopLoop()
        stopPolling()
        phase.value = 'idle'
        error.value = requestError.message
      } else if (requestError?.status === 429) {
        error.value = requestError.message
      }
    } finally {
      pollBusy = false
    }
  }, 500)
}

function finishCrash() {
  stopLoop()
  stopPolling()
  points = points.filter((point) => point.m <= crashPoint.value)
  multiplier.value = crashPoint.value
  phase.value = 'crashed'
  showCrash.value = true
  history.value = [crashPoint.value, ...history.value].slice(0, 8)
  const last = points[points.length - 1]
  if (!last || last.m < crashPoint.value) points.push({ t: elapsed.value + 0.02, m: crashPoint.value })
  paint()
  if (crashTimer) clearTimeout(crashTimer)
  crashTimer = setTimeout(() => {
    showCrash.value = false
  }, 2600)
}

async function startRound() {
  if (busy.value || running.value) return
  if (user.balance < stake.value) {
    error.value = 'Недостаточно звёзд для ставки'
    return
  }
  error.value = ''
  busy.value = true
  phase.value = 'loading'
  points = []
  elapsed.value = 0
  multiplier.value = 1
  showCrash.value = false
  paint()

  try {
    const response = await gamesApi.crash({ bet: stake.value, client_seed: crypto.randomUUID() })
    user.applyWallet(response)
    roundId.value = response.round_id || ''
    crashPoint.value = 0 // revealed only by /crash/state after the round ends
    points = [{ t: 0, m: 1 }]
    startTs = performance.now()
    phase.value = 'running'
    busy.value = false
    await nextTick()
    paint()
    raf = requestAnimationFrame(tick)
    startPolling()
  } catch (requestError) {
    phase.value = 'idle'
    busy.value = false
    error.value = requestError?.message || 'Не удалось получить раунд'
  }
}

async function settleAfterConflict(serverMessage) {
  if (phase.value !== 'running') {
    error.value = phase.value === 'cashed' ? 'Ставка уже забрана' : 'КРАШ! Вы не успели'
    return
  }
  try {
    const state = await gamesApi.crashState(roundId.value)
    if (state.status === 'crashed') {
      crashPoint.value = Math.max(1, Number(state.crash_point) || 1)
      error.value = 'КРАШ! Вы не успели'
      finishCrash()
    } else if (state.status === 'cashed') {
      stopLoop()
      stopPolling()
      phase.value = 'cashed'
      error.value = 'Ставка уже забрана'
      await user.fetchMe().catch(() => {})
    } else {
      error.value = serverMessage || 'Не удалось забрать ставку, попробуйте ещё раз'
    }
  } catch {
    // Could not read the round state; a 409 on cashout means the round is closed.
    crashPoint.value = Math.max(1, multiplier.value)
    error.value = 'КРАШ! Вы не успели'
    finishCrash()
  }
}

async function cashOut() {
  if (!running.value || busy.value) return
  busy.value = true
  const claimed = Math.max(1, Math.floor(multiplier.value * 100) / 100)
  try {
    const response = await gamesApi.crashCashout({ round_id: roundId.value, multiplier: claimed })
    stopLoop()
    stopPolling()
    phase.value = 'cashed'
    multiplier.value = Number(response.multiplier) || claimed
    user.applyWallet(response)
    playWin()
    paint()
  } catch (requestError) {
    if (requestError?.status === 409) {
      await settleAfterConflict(requestError.message)
    } else {
      error.value = requestError?.message || 'Не удалось забрать ставку'
    }
  } finally {
    busy.value = false
  }
}

function dismissCrash() {
  showCrash.value = false
}

function onResize() {
  paint()
}

onMounted(() => {
  paint()
  if (typeof ResizeObserver !== 'undefined' && chartWrap.value) {
    resizeObserver = new ResizeObserver(() => paint())
    resizeObserver.observe(chartWrap.value)
  } else {
    window.addEventListener('resize', onResize)
  }
})

onBeforeUnmount(() => {
  stopLoop()
  stopPolling()
  if (crashTimer) clearTimeout(crashTimer)
  resizeObserver?.disconnect()
  window.removeEventListener('resize', onResize)
})
</script>

<template>
  <div class="page crash-view">
    <header class="view-head">
      <div>
        <p class="eyebrow">Jackpot Casino · стол 02</p>
        <h1 class="page-title">Краш</h1>
        <p class="page-sub">Множитель растёт по экспоненте. Заберите, пока сервер не сжёг раунд.</p>
      </div>
      <div class="head-balance">
        <span class="coin"></span>
        <b>{{ formatStars(user.balance) }}</b>
      </div>
    </header>

    <section class="panel chart-panel">
      <div class="chart-head">
        <div class="chart-mult" :class="{ dead: phase === 'crashed', cashed: phase === 'cashed' }">
          <span class="mult-value">{{ displayMultiplier.toFixed(2) }}</span><span class="mult-x">×</span>
        </div>
        <div class="chart-meta">
          <span class="chart-status" :class="phase">{{ statusLine }}</span>
          <span v-if="roundId && phase !== 'idle'" class="chart-round">round {{ roundId.slice(0, 8) }}</span>
          <span v-else class="chart-round">crash · provably fair stub</span>
        </div>
        <div class="chart-potential">
          <span>Потенциал</span>
          <b>{{ formatStars(potential) }} ★</b>
        </div>
      </div>

      <div ref="chartWrap" class="chart-wrap" :class="{ shaking: phase === 'crashed' && showCrash }">
        <canvas ref="canvasRef" class="chart-canvas"></canvas>

        <div
          v-show="rider.visible"
          class="crash-rider"
          :class="{ dead: phase === 'crashed' }"
          :style="{ left: `${rider.x}%`, top: `${rider.y}%` }"
          aria-hidden="true"
        >
          <GiftAnimation :name="RIDER_ART" :speed="1" :loop="true" />
        </div>

        <transition name="crash-pop">
          <div v-if="showCrash" class="crash-overlay" @click="dismissCrash">
            <div class="crash-glow" aria-hidden="true"></div>
            <div class="crash-anim">
              <GiftAnimation name="crash-anim-DFL-t0bQ" :loop="false" :speed="1.2" eager />
            </div>
            <div class="crash-copy">
              <span class="crash-word" data-text="CRASH">CRASH</span>
              <b>×{{ crashPoint.toFixed(2) }}</b>
              <small>раунд сгорел</small>
            </div>
          </div>
        </transition>

        <div v-if="phase === 'loading'" class="loading-veil">
          <div class="veil-inner">
            <span class="spinner"></span>
            <span>Считаем точку</span>
          </div>
        </div>
      </div>

      <div v-if="error" class="error-line">{{ error }}</div>

      <div class="chart-foot">
        <div class="history-line">
          <span>История</span>
          <div class="history-chips">
            <b v-for="(item, index) in history.slice(0, 6)" :key="`${item}-${index}`" :class="{ red: item < 1.5, gold: item >= 5 }">
              {{ item.toFixed(2) }}×
            </b>
          </div>
        </div>

        <div class="bet-row">
          <label class="stake-field">
            <span>Ставка</span>
            <input
              class="input"
              type="number"
              inputmode="numeric"
              min="1"
              step="10"
              :value="stake"
              :disabled="running || busy"
              @input="onStakeInput"
              @blur="setStake(stake)"
            />
          </label>
          <button
            v-if="!running"
            class="btn btn-gold action-btn"
            type="button"
            :disabled="!canStart || user.balance < stake"
            @click="startRound"
          >
            <span v-if="busy" class="spinner-dot"></span>
            <span>{{ busy ? 'Запрос…' : 'Играть' }}</span>
          </button>
          <button
            v-else
            class="btn btn-danger action-btn cashout-btn"
            type="button"
            :disabled="busy"
            @click="cashOut"
          >
            <span v-if="busy" class="spinner-dot"></span>
            <span v-else>Забрать</span>
            <small v-if="!busy">{{ formatStars(potential) }} ★</small>
          </button>
        </div>

        <div class="bet-presets">
          <button
            v-for="preset in [100, 250, 500, 1000]"
            :key="preset"
            type="button"
            :class="{ active: stake === preset }"
            :disabled="running || busy"
            @click="setStake(preset)"
          >
            {{ preset }}
          </button>
        </div>
      </div>
    </section>

    <div class="mini-grid">
      <div class="mini-card">
        <span>Коэффициент роста</span>
        <b>e<sup>0.16t</sup></b>
      </div>
      <div class="mini-card">
        <span>Ваш кэшаут</span>
        <b>{{ phase === 'cashed' ? `${multiplier.toFixed(2)}×` : '—' }}</b>
      </div>
      <div class="mini-card">
        <span>Ставка</span>
        <b>{{ formatStars(stake) }} ★</b>
      </div>
    </div>

    <p class="rules">
      Точка взрыва определяется бэкендом до старта раунда. Запрос на кэшаут проверяется по
      серверному времени: множитель выше расчётного отклоняется.
    </p>
  </div>
</template>

<style scoped>
.crash-view {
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

.chart-panel {
  margin-top: 16px;
  overflow: hidden;
  border-radius: 22px;
}
.chart-head {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 14px 8px;
}
.chart-mult {
  display: flex;
  align-items: baseline;
  color: var(--gold-200);
  text-shadow: 0 0 24px rgba(255, 180, 30, 0.45);
  transition: color 0.2s;
}
.chart-mult.dead {
  color: var(--red);
  text-shadow: 0 0 26px rgba(255, 60, 80, 0.55);
}
.chart-mult.cashed {
  color: var(--green);
  text-shadow: 0 0 22px rgba(61, 220, 151, 0.45);
}
.mult-value {
  font-size: 38px;
  font-weight: 700;
  line-height: 1;
  letter-spacing: -0.04em;
  font-variant-numeric: tabular-nums;
}
.mult-x {
  font-size: 20px;
  font-weight: 700;
  color: var(--ink-400);
}
.chart-meta {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
}
.chart-status {
  overflow: hidden;
  font-size: 9.5px;
  font-weight: 600;
  color: var(--ink-300);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.chart-status.running {
  color: var(--gold-300);
}
.chart-status.crashed {
  color: #ff8b93;
}
.chart-status.cashed {
  color: var(--green);
}
.chart-round {
  overflow: hidden;
  font-size: 8px;
  letter-spacing: 0.06em;
  color: var(--ink-500);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.chart-potential {
  display: flex;
  margin-left: auto;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
  flex: none;
}
.chart-potential span {
  font-size: 8px;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.chart-potential b {
  font-size: 15px;
  font-variant-numeric: tabular-nums;
  color: var(--gold-200);
}

.chart-wrap {
  position: relative;
  height: 258px;
  margin: 0 8px;
  border-radius: 14px;
  overflow: hidden;
  background:
    radial-gradient(90% 80% at 50% 0%, rgba(255, 170, 30, 0.08), transparent 70%),
    #0a0703;
  box-shadow: inset 0 0 0 1px rgba(255, 207, 90, 0.08);
}
.chart-canvas {
  width: 100%;
  height: 100%;
  display: block;
}
.crash-rider {
  position: absolute;
  z-index: 6;
  width: 58px;
  height: 58px;
  margin: -29px 0 0 -29px;
  pointer-events: none;
  filter: drop-shadow(0 6px 12px rgba(0, 0, 0, 0.6)) drop-shadow(0 0 14px rgba(255, 190, 40, 0.5));
  transition: left 0.08s linear, top 0.08s linear;
}
.crash-rider.dead {
  filter: drop-shadow(0 6px 12px rgba(0, 0, 0, 0.6)) drop-shadow(0 0 16px rgba(255, 60, 60, 0.7));
  transform: rotate(18deg);
}
.chart-wrap.shaking {
  animation: chart-shake 0.5s cubic-bezier(0.36, 0.07, 0.19, 0.97) both;
}
@keyframes chart-shake {
  10%,
  90% {
    transform: translateX(-1px);
  }
  20%,
  80% {
    transform: translateX(2px);
  }
  30%,
  50%,
  70% {
    transform: translateX(-4px);
  }
  40%,
  60% {
    transform: translateX(4px);
  }
}

.crash-overlay {
  position: absolute;
  inset: 0;
  z-index: 15;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background:
    radial-gradient(60% 60% at 50% 46%, rgba(255, 60, 50, 0.34), transparent 70%),
    rgba(9, 3, 2, 0.76);
  backdrop-filter: blur(2px);
  -webkit-backdrop-filter: blur(2px);
  cursor: pointer;
  overflow: hidden;
}
.crash-glow {
  position: absolute;
  width: 240px;
  height: 240px;
  border-radius: 50%;
  background: repeating-conic-gradient(from 0deg, rgba(255, 70, 50, 0.2) 0deg 10deg, transparent 10deg 20deg);
  mask-image: radial-gradient(circle, #000 20%, transparent 68%);
  -webkit-mask-image: radial-gradient(circle, #000 20%, transparent 68%);
  animation: crash-spin 12s linear infinite;
}
@keyframes crash-spin {
  to {
    transform: rotate(360deg);
  }
}
.crash-anim {
  position: absolute;
  width: 190px;
  height: 190px;
  opacity: 0.9;
  filter: drop-shadow(0 0 26px rgba(255, 80, 40, 0.5));
}
.crash-copy {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
}
.crash-word {
  position: relative;
  font-size: 34px;
  font-weight: 800;
  letter-spacing: 0.16em;
  color: #fff;
  text-shadow:
    0 2px 0 #6b0a12,
    0 0 22px rgba(255, 60, 70, 0.9);
}
.crash-word::before,
.crash-word::after {
  content: attr(data-text);
  position: absolute;
  inset: 0;
  opacity: 0.65;
  mix-blend-mode: screen;
}
.crash-word::before {
  color: #ff2e3e;
  transform: translate(-2px, 1px);
  animation: glitch-a 2.2s steps(1) infinite;
}
.crash-word::after {
  color: #57b6ff;
  transform: translate(2px, -1px);
  animation: glitch-b 2.6s steps(1) infinite;
}
@keyframes glitch-a {
  0%,
  92%,
  100% {
    opacity: 0;
  }
  94% {
    opacity: 0.8;
  }
}
@keyframes glitch-b {
  0%,
  90%,
  100% {
    opacity: 0;
  }
  96% {
    opacity: 0.7;
  }
}
.crash-copy b {
  font-size: 30px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  color: #ffd2cf;
  text-shadow: 0 0 18px rgba(255, 70, 60, 0.8);
}
.crash-copy small {
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.24em;
  text-transform: uppercase;
  color: rgba(255, 190, 185, 0.7);
}
.crash-pop-enter-active,
.crash-pop-leave-active {
  transition: opacity 0.25s ease;
}
.crash-pop-enter-from,
.crash-pop-leave-to {
  opacity: 0;
}

.chart-foot {
  padding: 10px 14px 14px;
}
.history-line {
  display: flex;
  align-items: center;
  gap: 8px;
}
.history-line > span {
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.history-chips {
  display: flex;
  min-width: 0;
  gap: 4px;
  overflow: hidden;
}
.history-chips b {
  padding: 2px 6px;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.04);
  font-size: 9px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--ink-300);
  white-space: nowrap;
}
.history-chips b.red {
  color: #ff8b93;
  background: rgba(255, 77, 94, 0.08);
}
.history-chips b.gold {
  color: var(--gold-300);
  background: rgba(255, 207, 90, 0.09);
}

.bet-row {
  display: grid;
  grid-template-columns: 108px 1fr;
  gap: 8px;
  margin-top: 12px;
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
.cashout-btn {
  flex-direction: column;
  gap: 0;
}
.cashout-btn small {
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0;
  opacity: 0.8;
}
.bet-presets {
  margin-top: 8px;
}

.error-line {
  margin: 8px 14px 0;
  padding: 8px 10px;
  border-radius: 10px;
  border: 1px solid rgba(255, 77, 94, 0.3);
  background: rgba(255, 77, 94, 0.08);
  font-size: 10.5px;
  line-height: 1.4;
  color: #ffb9be;
}

.mini-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
  margin-top: 12px;
}
.mini-card {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 9px 10px;
  border-radius: 12px;
  border: 1px solid rgba(255, 207, 90, 0.08);
  background: rgba(255, 255, 255, 0.02);
}
.mini-card span {
  font-size: 7.5px;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.mini-card b {
  font-size: 12px;
  font-weight: 700;
  color: var(--ink-200);
}
.mini-card sup {
  font-size: 8px;
}
.rules {
  margin: 14px 2px 0;
  font-size: 9.5px;
  line-height: 1.5;
  color: var(--ink-500);
}

@media (max-width: 360px) {
  .chart-head {
    flex-wrap: wrap;
  }
  .chart-potential {
    margin-left: 0;
  }
  .mult-value {
    font-size: 32px;
  }
}
</style>
