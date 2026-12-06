<script setup>
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'
import GiftAnimation from '@/components/GiftAnimation.vue'
import { GIFT_LIST, giftMeta } from '@/lib/giftMeta'
import { gamesApi } from '@/lib/api'
import { useUserStore } from '@/stores/user'
import { formatStars } from '@/lib/format'
import { useSound } from '@/lib/sound'

const CELL_W = 96
const CELL_GAP = 8
const STEP = CELL_W + CELL_GAP
const REEL_LENGTH = 16
const WIN_INDEX = 13
const SPIN_MS = 4600

const user = useUserStore()
const { playWin } = useSound()

const items = GIFT_LIST
const source = ref(items[1])
const target = ref(items[9])
const picker = ref('')

const phase = ref('idle') // idle | loading | spinning | done
const result = ref(null)
const error = ref('')
const notice = ref(false)
const viewport = ref(null)
const strip = ref(null)

const reel = ref(buildReel(items, items[9].art))
const stripStyle = ref({ transform: 'translate3d(0,0,0)', transition: 'none' })
const idleMarquee = ref(true)

let settleTimer = null

const busy = computed(() => phase.value === 'loading' || phase.value === 'spinning')
const stripItems = computed(() => [...reel.value, ...reel.value])

const chanceBp = computed(() => {
  if (!source.value || !target.value) return 0
  if (target.value.value <= source.value.value) return 0
  return Math.max(1, Math.min(9500, Math.round((source.value.value / target.value.value) * 9500)))
})
const chancePercent = computed(() => chanceBp.value / 100)
const chanceLabel = computed(() => `${chancePercent.value.toFixed(1)}%`)
const ratio = computed(() =>
  source.value && target.value ? (target.value.value / source.value.value).toFixed(2) : '0',
)
const canSpin = computed(
  () =>
    !busy.value &&
    !user.isBanned &&
    target.value.value > source.value.value &&
    user.balance >= source.value.value,
)

function buildReel(list, winnerArt) {
  const arts = list.map((item) => item.art)
  const strip = Array.from({ length: REEL_LENGTH }, () => arts[Math.floor(Math.random() * arts.length)])
  strip[WIN_INDEX] = winnerArt
  return strip
}

function clearTimers() {
  if (settleTimer) {
    clearTimeout(settleTimer)
    settleTimer = null
  }
}

function openPicker(which) {
  if (busy.value) return
  picker.value = which
}

function chooseItem(item) {
  if (picker.value === 'source') {
    if (item.art === target.value.art) target.value = source.value
    source.value = item
  } else if (picker.value === 'target') {
    if (item.art === source.value.art) source.value = target.value
    target.value = item
  }
  picker.value = ''
  result.value = null
  phase.value = 'idle'
  reel.value = buildReel(items, target.value.art)
  stripStyle.value = { transform: 'translate3d(0,0,0)', transition: 'none' }
  idleMarquee.value = true
}

function swapItems() {
  if (busy.value) return
  const next = source.value
  source.value = target.value
  target.value = next
  result.value = null
  phase.value = 'idle'
}

function chooseFromInventory(item) {
  if (busy.value) return
  if (item.art === target.value.art) {
    target.value = source.value
  }
  source.value = item
  result.value = null
  phase.value = 'idle'
  reel.value = buildReel(items, target.value.art)
  stripStyle.value = { transform: 'translate3d(0,0,0)', transition: 'none' }
  idleMarquee.value = true
}

function targetTransform(index) {
  const width = viewport.value?.clientWidth || 360
  const shift = width / 2 - (index * STEP + CELL_W / 2)
  return `translate3d(${Math.round(shift)}px, 0, 0)`
}

async function spin() {
  if (busy.value) return
  // Upgrader is parked until the backend re-opens it (UPGRADE_ENABLED).
  notice.value = true
}

async function spinLegacy() {
  if (busy.value) return
  if (target.value.value <= source.value.value) {
    error.value = 'Цель должна быть дороже выбранного предмета'
    return
  }
  if (user.balance < source.value.value) {
    error.value = 'Недостаточно звёзд: предмет стоит ' + formatStars(source.value.value) + ' ★'
    return
  }

  error.value = ''
  result.value = null
  phase.value = 'loading'
  clearTimers()

  try {
    const response = await gamesApi.upgrade({
      source: source.value.art,
      target: target.value.art,
      client_seed: crypto.randomUUID(),
    })
    user.applyWallet(response)

    const winnerArt = response.won ? target.value.art : source.value.art
    reel.value = buildReel(items, winnerArt)
    idleMarquee.value = false
    stripStyle.value = { transform: 'translate3d(0,0,0)', transition: 'none' }
    await nextTick()
    if (strip.value) void strip.value.offsetWidth

    stripStyle.value = {
      transform: targetTransform(WIN_INDEX),
      transition: `transform ${SPIN_MS}ms cubic-bezier(0.12, 0.72, 0.13, 1)`,
    }
    phase.value = 'spinning'

    settleTimer = setTimeout(() => {
      const won = Boolean(response.won)
      result.value = {
        won,
        item: won ? target.value : source.value,
        chance: Number(response.chance_bp) / 100,
        roll: Number(response.roll_bp) / 100,
        payout: Number(response.payout) || 0,
        ratio,
      }
      phase.value = 'done'
      if (won) playWin()
    }, SPIN_MS + 120)
  } catch (requestError) {
    phase.value = 'idle'
    error.value = requestError?.message || 'Апгрейд не прошёл'
  }
}

function reset() {
  if (busy.value) return
  result.value = null
  phase.value = 'idle'
  idleMarquee.value = true
  stripStyle.value = { transform: 'translate3d(0,0,0)', transition: 'none' }
  reel.value = buildReel(items, target.value.art)
}

onBeforeUnmount(clearTimers)
</script>

<template>
  <div class="page upgrade-view">
    <header class="view-head">
      <div>
        <p class="eyebrow">Jackpot Casino · стол 06</p>
        <h1 class="page-title">Апгрейд</h1>
        <p class="page-sub">Меняйте подарок на дороже. Шанс считает сервер: 95% от честного отношения.</p>
      </div>
      <div class="head-balance">
        <span class="coin">★</span>
        <b>{{ formatStars(user.balance) }}</b>
      </div>
    </header>

    <section class="panel upgrade-panel">
      <div class="slots-row">
        <button class="item-slot" type="button" :disabled="busy" @click="openPicker('source')">
          <span class="slot-label">Ваш предмет</span>
          <span class="slot-art">
            <GiftAnimation :name="source.art" :speed="0.9" />
          </span>
          <span class="slot-name">{{ source.label }}</span>
          <span class="slot-value">{{ formatStars(source.value) }} ★</span>
          <span class="slot-edit">сменить</span>
        </button>

        <div class="chance-box">
          <div class="chance-ring" :style="{ '--arc': `${chancePercent}%` }">
            <span class="chance-arc" aria-hidden="true"></span>
            <div class="chance-inner">
              <b>{{ chanceLabel }}</b>
              <span>x{{ ratio }}</span>
            </div>
          </div>
          <button class="swap-btn" type="button" :disabled="busy" @click="swapItems" aria-label="Поменять местами">
            ⇄
          </button>
        </div>

        <button class="item-slot target" type="button" :disabled="busy" @click="openPicker('target')">
          <span class="slot-label">Цель</span>
          <span class="slot-art">
            <GiftAnimation :name="target.art" :speed="0.9" />
          </span>
          <span class="slot-name">{{ target.label }}</span>
          <span class="slot-value">{{ formatStars(target.value) }} ★</span>
          <span class="slot-edit">сменить</span>
        </button>
      </div>

      <div ref="viewport" class="reel-viewport" :class="{ spinning: phase === 'spinning' }">
        <div class="reel-strip" :class="{ idle: idleMarquee && phase !== 'spinning' }" :style="stripStyle">
          <div
            v-for="(name, index) in stripItems"
            :key="`${index}-${name}`"
            class="reel-cell"
            :class="{ winner: result && index === WIN_INDEX && !busy }"
          >
            <GiftAnimation :name="name" :speed="0.75" :lite="idleMarquee || index >= REEL_LENGTH" :paused="idleMarquee" />
          </div>
        </div>
        <div class="reel-fade reel-fade-left" aria-hidden="true"></div>
        <div class="reel-fade reel-fade-right" aria-hidden="true"></div>
        <div class="reel-marker" aria-hidden="true"></div>

        <div v-if="phase === 'loading'" class="loading-veil">
          <div class="veil-inner">
            <span class="spinner"></span>
            <span>Сервер считает бросок</span>
          </div>
        </div>
      </div>

      <p v-if="error" class="error-line">{{ error }}</p>

      <div class="upgrade-controls">
        <button class="btn upgrade-btn btn-block" type="button" :disabled="busy" @click="spin">
          <span v-if="busy" class="spinner-dot"></span>
          <span v-else>Апгрейд</span>
          <span class="upgrade-btn-sub">{{ source.label }} → {{ target.label }}</span>
        </button>
        <div class="upgrade-meta">
          <span>Ставка: <b>{{ formatStars(source.value) }} ★</b></span>
          <span>Шанс: <b>{{ chanceLabel }}</b></span>
          <span>Выигрыш: <b>{{ formatStars(target.value) }} ★</b></span>
        </div>
      </div>
    </section>

    <transition name="result-pop">
      <section
        v-if="result"
        class="result-panel panel"
        :class="result.won ? 'won' : 'lost'"
        @click="reset"
      >
        <div class="result-art">
          <GiftAnimation :name="result.item.art" :speed="1" eager />
        </div>
        <div class="result-copy">
          <span class="eyebrow">{{ result.won ? 'Апгрейд удачен' : 'Предмет сгорел' }}</span>
          <h3>{{ result.item.label }}</h3>
          <p>шанс {{ result.chance.toFixed(1) }}% · ролл {{ result.roll.toFixed(1) }} · x{{ result.ratio }}</p>
        </div>
        <div class="result-pay">
          <span>{{ result.won ? 'На балансе' : 'Потеряно' }}</span>
          <b>{{ result.won ? `+${formatStars(result.payout)} ★` : `${formatStars(result.item.value)} ★` }}</b>
        </div>
        <button class="btn btn-ghost btn-sm result-again" type="button" @click.stop="reset">Ещё раз</button>
      </section>
    </transition>

    <div class="section-head">
      <h2>Инвентарь</h2>
      <span>{{ items.length }} предметов</span>
    </div>
    <div class="inventory">
      <button
        v-for="item in items"
        :key="item.art"
        type="button"
        class="inv-item"
        :class="[`tier-${item.tier}`, { active: item.art === source.art }]"
        :disabled="busy"
        @click="chooseFromInventory(item)"
      >
        <span class="inv-art"><GiftAnimation :name="item.art" :speed="0.8" lite /></span>
        <span class="inv-name">{{ item.label }}</span>
        <span class="inv-value">{{ formatStars(item.value) }} ★</span>
      </button>
    </div>

    <div class="fair-card panel">
      <p>
        Шанс = 95% × (ваш предмет / цель). Обе величины хранит сервер, клиент только показывает
        результат броска. Апгрейд необратим: при провале предмет сгорает.
      </p>
      <div class="fair-badges">
        <span>RNG: secrets</span>
        <span>roll: 0–10000 bp</span>
        <span>edge: 5%</span>
      </div>
    </div>

    <Teleport to="body">
      <transition name="sheet">
        <div v-if="picker" class="sheet-overlay" @click.self="picker = ''">
          <div class="sheet panel">
            <div class="sheet-head">
              <b>{{ picker === 'source' ? 'Ваш предмет' : 'Что хотите получить' }}</b>
              <button class="sheet-close" type="button" @click="picker = ''">✕</button>
            </div>
            <div class="sheet-grid">
              <button
                v-for="item in items"
                :key="item.art"
                type="button"
                class="sheet-item"
                :class="[`tier-${item.tier}`]"
                @click="chooseItem(item)"
              >
                <span class="sheet-art"><GiftAnimation :name="item.art" :speed="0.85" lite /></span>
                <span class="sheet-name">{{ item.label }}</span>
                <span class="sheet-value">{{ formatStars(item.value) }} ★</span>
              </button>
            </div>
          </div>
        </div>
      </transition>
    </Teleport>

    <Teleport to="body">
      <div v-if="notice" class="notice-overlay" @click.self="notice = false">
          <div class="notice-card panel">
            <span class="notice-mark" aria-hidden="true">!</span>
            <b>ВРЕМЕННО НЕ РАБОТАЕТ</b>
            <p>Апгрейд ушёл на доработку. Предметы и шансы уже видны — запуск включим после правок бэкенда.</p>
            <div class="notice-actions">
              <router-link to="/" class="btn btn-gold btn-sm" @click="notice = false">К столам</router-link>
              <button class="btn btn-ghost btn-sm" type="button" @click="notice = false">Понятно</button>
            </div>
          </div>
        </div>
    </Teleport>
  </div>
</template>

<style scoped>
.upgrade-view {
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
.coin {
  color: var(--gold-400);
  font-size: 11px;
}

.upgrade-panel {
  margin-top: 16px;
  padding: 12px 12px 14px;
  border-radius: 22px;
}
.slots-row {
  display: grid;
  grid-template-columns: 1fr 86px 1fr;
  align-items: center;
  gap: 6px;
}
.item-slot {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 9px 6px 8px;
  border-radius: 16px;
  border: 1px solid rgba(255, 207, 90, 0.14);
  background:
    radial-gradient(70% 60% at 50% 0%, rgba(255, 255, 255, 0.06), transparent 70%),
    linear-gradient(180deg, rgba(34, 23, 10, 0.9), rgba(11, 8, 3, 0.94));
  transition: border-color 0.16s, transform 0.16s;
}
.item-slot:hover:not(:disabled) {
  border-color: rgba(255, 207, 90, 0.4);
  transform: translateY(-1px);
}
.item-slot.target {
  border-color: rgba(87, 182, 255, 0.28);
}
.slot-label {
  font-size: 7.5px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.slot-art {
  width: 54px;
  height: 54px;
}
.slot-name {
  max-width: 100%;
  overflow: hidden;
  font-size: 10px;
  font-weight: 600;
  color: var(--ink-200);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.slot-value {
  font-size: 11px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--gold-300);
}
.slot-edit {
  font-size: 7.5px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--ink-500);
  text-decoration: underline dotted;
}

.chance-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}
.chance-ring {
  position: relative;
  display: grid;
  place-items: center;
  width: 72px;
  height: 72px;
  border-radius: 50%;
}
.chance-arc {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background: conic-gradient(from -90deg, #57b6ff 0 var(--arc), rgba(255, 255, 255, 0.07) var(--arc) 100%);
  mask: radial-gradient(farthest-side, #0000 calc(100% - 8px), #000 0);
  -webkit-mask: radial-gradient(farthest-side, #0000 calc(100% - 8px), #000 0);
}
.chance-inner {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
  transform: scale(1);
  background: linear-gradient(180deg, rgba(20, 14, 6, 0.98), rgba(9, 6, 3, 0.98));
  border-radius: 50%;
  padding: 12px;
}
.chance-inner b {
  font-size: 15px;
  font-weight: 800;
  color: #cfe8ff;
  text-shadow: 0 0 12px rgba(87, 182, 255, 0.5);
}
.chance-inner span {
  font-size: 8px;
  color: var(--ink-400);
}
.swap-btn {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: 1px solid rgba(255, 207, 90, 0.2);
  background: rgba(255, 207, 90, 0.06);
  font-size: 13px;
  color: var(--gold-300);
}

.reel-viewport {
  position: relative;
  height: 108px;
  margin-top: 12px;
  overflow: hidden;
  border-radius: 14px;
  border: 1px solid rgba(87, 182, 255, 0.14);
  background:
    radial-gradient(90% 130% at 50% 0%, rgba(87, 182, 255, 0.12), transparent 66%),
    linear-gradient(180deg, #0a0703, #060402);
}
.reel-strip {
  position: absolute;
  top: 0;
  left: 0;
  display: flex;
  gap: 8px;
  height: 108px;
  padding: 12px 0;
  will-change: transform;
}
.reel-strip.idle {
  animation: reel-idle 42s linear infinite;
}
@keyframes reel-idle {
  to {
    transform: translate3d(-50%, 0, 0);
  }
}
.reel-cell {
  width: 96px;
  height: 84px;
  flex: none;
  border-radius: 12px;
  background:
    radial-gradient(circle at 50% 32%, rgba(255, 255, 255, 0.07), transparent 62%),
    linear-gradient(180deg, rgba(31, 22, 9, 0.94), rgba(12, 8, 3, 0.96));
  box-shadow: inset 0 0 0 1px rgba(255, 207, 90, 0.1);
}
.reel-cell.winner {
  box-shadow:
    inset 0 0 0 2px #57b6ff,
    0 0 22px rgba(87, 182, 255, 0.45);
}
.reel-fade {
  position: absolute;
  top: 0;
  bottom: 0;
  z-index: 5;
  width: 34px;
  pointer-events: none;
}
.reel-fade-left {
  left: 0;
  background: linear-gradient(90deg, #080502 10%, transparent);
}
.reel-fade-right {
  right: 0;
  background: linear-gradient(270deg, #080502 10%, transparent);
}
.reel-marker {
  position: absolute;
  z-index: 6;
  top: 0;
  bottom: 0;
  left: 50%;
  width: 100px;
  transform: translateX(-50%);
  pointer-events: none;
  border-left: 1px solid rgba(87, 182, 255, 0.6);
  border-right: 1px solid rgba(87, 182, 255, 0.6);
}

.upgrade-controls {
  margin-top: 12px;
}
.upgrade-btn {
  flex-direction: column;
  gap: 1px;
  height: 54px;
  color: #fff;
  background: linear-gradient(180deg, #63a6ff, #3d88fb 55%, #2a6fd8);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.4),
    0 8px 22px rgba(61, 136, 251, 0.3);
}
.upgrade-btn:disabled {
  filter: grayscale(0.4) brightness(0.7);
}
.upgrade-btn-sub {
  font-size: 8px;
  font-weight: 600;
  letter-spacing: 0.04em;
  opacity: 0.8;
  text-transform: none;
}
.upgrade-meta {
  display: flex;
  justify-content: space-between;
  gap: 6px;
  margin-top: 9px;
  padding: 8px 10px;
  border-radius: 11px;
  background: rgba(255, 255, 255, 0.02);
  border: 1px solid rgba(255, 255, 255, 0.05);
  font-size: 9px;
  color: var(--ink-500);
}
.upgrade-meta b {
  color: var(--ink-200);
}
.error-line {
  margin-top: 9px;
  padding: 8px 10px;
  border-radius: 10px;
  border: 1px solid rgba(255, 77, 94, 0.3);
  background: rgba(255, 77, 94, 0.08);
  font-size: 10.5px;
  color: #ffb9be;
}

.result-panel {
  position: relative;
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 10px;
  padding: 12px;
  border-radius: 18px;
  cursor: pointer;
}
.result-panel.won {
  border-color: rgba(61, 220, 151, 0.4);
  box-shadow: 0 0 26px rgba(61, 220, 151, 0.12);
}
.result-panel.lost {
  border-color: rgba(255, 77, 94, 0.4);
}
.result-art {
  width: 66px;
  height: 66px;
  flex: none;
}
.result-copy {
  min-width: 0;
}
.result-copy h3 {
  margin-top: 2px;
  font-size: 16px;
  font-weight: 700;
}
.result-copy p {
  margin-top: 2px;
  overflow: hidden;
  font-size: 9.5px;
  color: var(--ink-400);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.result-pay {
  display: flex;
  margin-left: auto;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
  flex: none;
}
.result-pay span {
  font-size: 8px;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.result-pay b {
  font-size: 16px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.result-panel.won .result-pay b {
  color: var(--green);
}
.result-panel.lost .result-pay b {
  color: #ff8b93;
}
.result-again {
  position: absolute;
  right: 10px;
  bottom: 8px;
  height: 26px;
  padding: 0 9px;
  font-size: 8.5px;
}
.result-pop-enter-active {
  transition: opacity 0.28s, transform 0.28s cubic-bezier(0.2, 0.9, 0.3, 1.2);
}
.result-pop-enter-from {
  opacity: 0;
  transform: translateY(10px) scale(0.97);
}

.inventory {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
}
.inv-item {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 8px 5px 7px;
  border-radius: 13px;
  border: 1px solid rgba(255, 255, 255, 0.05);
  background:
    radial-gradient(80% 60% at 50% 0%, color-mix(in srgb, var(--tier, #ffcf5a) 8%, transparent), transparent 70%),
    linear-gradient(180deg, rgba(28, 20, 9, 0.82), rgba(10, 7, 3, 0.9));
  transition: border-color 0.16s, transform 0.16s;
}
.inv-item:hover:not(:disabled) {
  transform: translateY(-1px);
  border-color: color-mix(in srgb, var(--tier, #ffcf5a) 40%, transparent);
}
.inv-item.active {
  border-color: #57b6ff;
  box-shadow: 0 0 14px rgba(87, 182, 255, 0.25);
}
.inv-art {
  width: 44px;
  height: 44px;
}
.inv-name {
  max-width: 100%;
  overflow: hidden;
  font-size: 9px;
  color: var(--ink-300);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.inv-value {
  font-size: 10px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--gold-300);
}

.fair-card {
  margin-top: 14px;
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
  border: 1px solid rgba(87, 182, 255, 0.18);
  background: rgba(87, 182, 255, 0.06);
  font-size: 8px;
  font-weight: 700;
  color: #a9d2ff;
}

.sheet-overlay {
  position: fixed;
  inset: 0;
  z-index: 95;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  background: rgba(4, 3, 1, 0.72);
  backdrop-filter: blur(5px);
  -webkit-backdrop-filter: blur(5px);
}
.sheet {
  width: 100%;
  max-width: var(--shell);
  max-height: 74vh;
  display: flex;
  flex-direction: column;
  border-radius: 22px 22px 0 0;
  padding: 12px 12px calc(16px + env(safe-area-inset-bottom, 0px));
  background:
    radial-gradient(90% 50% at 50% 0%, rgba(87, 182, 255, 0.12), transparent 70%),
    linear-gradient(180deg, #1c1508, #0b0703);
}
.sheet-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 2px 4px 10px;
}
.sheet-head b {
  font-size: 13px;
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
.sheet-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 7px;
  overflow-y: auto;
  padding-right: 2px;
}
.sheet-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 9px 5px 8px;
  border-radius: 14px;
  border: 1px solid rgba(255, 255, 255, 0.06);
  background:
    radial-gradient(80% 60% at 50% 0%, color-mix(in srgb, var(--tier, #ffcf5a) 9%, transparent), transparent 70%),
    linear-gradient(180deg, rgba(30, 21, 10, 0.86), rgba(11, 8, 3, 0.92));
}
.sheet-item:hover {
  border-color: color-mix(in srgb, var(--tier, #ffcf5a) 45%, transparent);
}
.sheet-art {
  width: 48px;
  height: 48px;
}
.sheet-name {
  max-width: 100%;
  overflow: hidden;
  font-size: 9px;
  color: var(--ink-300);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.sheet-value {
  font-size: 10px;
  font-weight: 700;
  color: var(--gold-300);
}
.sheet-enter-active {
  transition: opacity 0.22s;
}
.sheet-enter-active .sheet {
  transition: transform 0.3s cubic-bezier(0.2, 0.9, 0.3, 1);
}
.sheet-enter-from {
  opacity: 0;
}
.sheet-enter-from .sheet {
  transform: translateY(30px);
}

@media (max-width: 380px) {
  .slots-row {
    grid-template-columns: 1fr 74px 1fr;
  }
  .chance-ring {
    width: 62px;
    height: 62px;
  }
}

.notice-overlay {
  position: fixed;
  inset: 0;
  z-index: 96;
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
  border: 1px solid rgba(87, 182, 255, 0.5);
  background: rgba(87, 182, 255, 0.08);
  font-size: 22px;
  font-weight: 800;
  color: #a9d2ff;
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
</style>
