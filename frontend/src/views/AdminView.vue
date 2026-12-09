<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { adminApi } from '@/lib/api'
import { useUserStore } from '@/stores/user'
import { formatStars } from '@/lib/format'

const user = useUserStore()
const isAdmin = computed(() => user.id === 87 || user.id === 332)

const chanceUserId = ref('')
const chanceValue = ref(1.5)
const chanceInput = ref('')
const chanceBusy = ref(false)
const chanceNotice = ref('')

const balanceUserId = ref('')
const balanceAmount = ref('')
const balanceBusy = ref('')
const balanceNotice = ref('')

const banUserId = ref('')
const banBusy = ref('')
const banNotice = ref('')

const broadcastText = ref('')
const broadcastBusy = ref(false)
const broadcastNotice = ref('')

const logs = ref([])

function message(error, fallback) {
  return error?.message || fallback
}

async function loadChance() {
  const id = Number(chanceUserId.value)
  if (!Number.isFinite(id) || id <= 0) {
    chanceNotice.value = 'Введите ID пользователя'
    return
  }
  chanceBusy.value = true
  chanceNotice.value = ''
  try {
    const data = await adminApi.getWinChance(id)
    chanceValue.value = Number.isFinite(Number(data.win_chance_mod)) ? Number(data.win_chance_mod) : 1.5
    chanceInput.value = String(chanceValue.value)
  } catch (error) {
    chanceNotice.value = message(error, 'Не удалось загрузить шанс')
  } finally {
    chanceBusy.value = false
  }
}

async function changeChance(payload) {
  const id = Number(chanceUserId.value)
  if (!Number.isFinite(id) || id <= 0) {
    chanceNotice.value = 'Введите ID пользователя'
    return
  }
  chanceBusy.value = true
  chanceNotice.value = ''
  try {
    const data = await adminApi.setWinChance({ user_id: id, ...payload })
    chanceValue.value = Number.isFinite(Number(data.win_chance_mod)) ? Number(data.win_chance_mod) : 1.5
    chanceInput.value = String(chanceValue.value)
  } catch (error) {
    chanceNotice.value = message(error, 'Не удалось изменить шанс')
  } finally {
    chanceBusy.value = false
  }
}

async function setChanceExact() {
  const value = Number(String(chanceInput.value).replace(',', '.'))
  if (!Number.isFinite(value) || value < 0 || value > 100) {
    chanceNotice.value = 'Шанс — число от 0 до 100'
    return
  }
  await changeChance({ value: Math.round(value * 10) / 10 })
}

async function changeBalance(action) {
  const userId = Number(balanceUserId.value)
  const amount = Number(balanceAmount.value)
  if (!Number.isFinite(userId) || userId <= 0 || !Number.isFinite(amount) || amount <= 0) {
    balanceNotice.value = 'Нужны ID и положительная сумма'
    return
  }
  balanceBusy.value = action
  balanceNotice.value = ''
  try {
    await adminApi[action]({ user_id: userId, amount: Math.round(amount) })
    balanceNotice.value = `${action === 'grant' ? 'Начислено' : 'Списано'} ${formatStars(amount)} ★ пользователю ${userId}`
  } catch (error) {
    balanceNotice.value = message(error, 'Операция не прошла')
  } finally {
    balanceBusy.value = ''
  }
}

async function changeBan(banned) {
  const userId = Number(banUserId.value)
  if (!Number.isFinite(userId) || userId <= 0) {
    banNotice.value = 'Введите ID пользователя'
    return
  }
  banBusy.value = banned ? 'ban' : 'unban'
  banNotice.value = ''
  try {
    await (banned ? adminApi.ban({ user_id: userId, banned: true }) : adminApi.unban({ user_id: userId }))
    banNotice.value = banned ? `Пользователь ${userId} заблокирован` : `Пользователь ${userId} разблокирован`
  } catch (error) {
    banNotice.value = message(error, 'Операция не прошла')
  } finally {
    banBusy.value = ''
  }
}

async function broadcast() {
  const text = broadcastText.value.trim()
  if (!text) {
    broadcastNotice.value = 'Введите текст сообщения'
    return
  }
  broadcastBusy.value = true
  broadcastNotice.value = ''
  try {
    const data = await adminApi.broadcast(text)
    broadcastNotice.value = `Отправлено ${data.sent} из ${data.total} пользователей`
    broadcastText.value = ''
  } catch (error) {
    broadcastNotice.value = message(error, 'Рассылка не прошла')
  } finally {
    broadcastBusy.value = false
  }
}

async function loadLogs() {
  try {
    logs.value = (await adminApi.logs(30)).items || []
  } catch {
    logs.value = []
  }
}

watch(chanceUserId, (value) => {
  if (/^\d+$/.test(String(value).trim()) && Number(value) > 0) loadChance()
})

onMounted(() => {
  if (isAdmin.value) loadLogs()
})
</script>

<template>
  <div class="page admin-view">
    <header class="view-head">
      <div>
        <p class="eyebrow">Jackpot Casino · service</p>
        <h1 class="page-title">Админ-панель</h1>
        <p class="page-sub">Доступно только для ID 87 и 332. Все действия пишутся в AdminLog.</p>
      </div>
      <div class="head-balance">
        <span class="coin">★</span>
        <b>{{ formatStars(user.balance) }}</b>
      </div>
    </header>

    <div v-if="!user.loaded" class="gate panel">
      <span class="spinner"></span>
      <p>Проверяем права…</p>
    </div>

    <div v-else-if="!isAdmin" class="gate panel">
      <span class="gate-mark">!</span>
      <b>У вас нет прав</b>
      <p>Панель доступна только администраторам с ID 87 или 332.</p>
      <router-link to="/" class="btn btn-ghost btn-sm">На главную</router-link>
    </div>

    <template v-else>
      <section class="panel block">
        <div class="block-head">
          <span class="block-icon">%</span>
          <div>
            <h2>Win Chance</h2>
            <p>Текущий шанс: {{ chanceValue.toFixed(1) }}%</p>
          </div>
        </div>
        <label class="field">
          <span>ID пользователя</span>
          <input v-model="chanceUserId" class="input" type="number" min="1" inputmode="numeric" placeholder="87" />
        </label>
        <div class="btn-row">
          <button class="btn btn-gold btn-sm" type="button" :disabled="chanceBusy" @click="changeChance({ delta: 0.5 })">
            +
          </button>
          <button class="btn btn-ghost btn-sm" type="button" :disabled="chanceBusy" @click="changeChance({ delta: -0.5 })">
            −
          </button>
          <button class="btn btn-ghost btn-sm" type="button" :disabled="chanceBusy" @click="changeChance({ reset: true })">
            Сброс
          </button>
        </div>
        <div class="btn-row">
          <input
            v-model="chanceInput"
            class="input"
            type="number"
            min="0"
            max="100"
            step="0.1"
            inputmode="decimal"
            placeholder="Точный шанс %"
          />
          <button class="btn btn-gold btn-sm" type="button" :disabled="chanceBusy" @click="setChanceExact">
            Установить
          </button>
        </div>
        <p v-if="chanceNotice" class="notice-line">{{ chanceNotice }}</p>
        <small class="block-foot">Шаг ±0.5%. 1.5 = обычные шансы игры. Любое другое значение — фиксированный % побед: 0 = никогда не выиграет, 100 = всегда.</small>
      </section>

      <section class="panel block">
        <div class="block-head">
          <span class="block-icon">★</span>
          <div>
            <h2>Баланс</h2>
            <p>Выдача и списание звёзд</p>
          </div>
        </div>
        <div class="two-fields">
          <label class="field">
            <span>ID пользователя</span>
            <input v-model="balanceUserId" class="input" type="number" min="1" inputmode="numeric" placeholder="87" />
          </label>
          <label class="field">
            <span>Сумма</span>
            <input v-model="balanceAmount" class="input" type="number" min="1" inputmode="numeric" placeholder="1000" />
          </label>
        </div>
        <div class="btn-row">
          <button class="btn btn-gold btn-sm" type="button" :disabled="!!balanceBusy" @click="changeBalance('grant')">
            <span v-if="balanceBusy === 'grant'" class="spinner-dot"></span>
            <span>Выдать звезды</span>
          </button>
          <button class="btn btn-ghost btn-sm" type="button" :disabled="!!balanceBusy" @click="changeBalance('take')">
            <span v-if="balanceBusy === 'take'" class="spinner-dot"></span>
            <span>Забрать звезды</span>
          </button>
        </div>
        <p v-if="balanceNotice" class="notice-line">{{ balanceNotice }}</p>
      </section>

      <section class="panel block">
        <div class="block-head">
          <span class="block-icon">⊘</span>
          <div>
            <h2>Блокировка</h2>
            <p>Доступ к столам и пополнению</p>
          </div>
        </div>
        <label class="field">
          <span>ID пользователя</span>
          <input v-model="banUserId" class="input" type="number" min="1" inputmode="numeric" placeholder="87" />
        </label>
        <div class="btn-row">
          <button class="btn btn-danger btn-sm" type="button" :disabled="!!banBusy" @click="changeBan(true)">
            <span v-if="banBusy === 'ban'" class="spinner-dot"></span>
            <span>Заблокировать</span>
          </button>
          <button class="btn btn-ghost btn-sm" type="button" :disabled="!!banBusy" @click="changeBan(false)">
            <span v-if="banBusy === 'unban'" class="spinner-dot"></span>
            <span>Разблокировать</span>
          </button>
        </div>
        <p v-if="banNotice" class="notice-line">{{ banNotice }}</p>
      </section>

      <section class="panel block">
        <div class="block-head">
          <span class="block-icon">✉</span>
          <div>
            <h2>Массовая рассылка</h2>
            <p>Сообщение уходит от имени бота всем пользователям</p>
          </div>
        </div>
        <label class="field">
          <span>Текст сообщения</span>
          <textarea v-model="broadcastText" class="input textarea" rows="4" maxlength="4000" placeholder="Сообщение для всех игроков"></textarea>
        </label>
        <button class="btn btn-gold btn-sm broadcast-btn" type="button" :disabled="broadcastBusy" @click="broadcast">
          <span v-if="broadcastBusy" class="spinner-dot"></span>
          <span>{{ broadcastBusy ? 'Отправляем…' : 'Разослать' }}</span>
        </button>
        <p v-if="broadcastNotice" class="notice-line">{{ broadcastNotice }}</p>
      </section>

      <div class="section-head">
        <h2>Журнал действий</h2>
        <button class="refresh-btn" type="button" @click="loadLogs">обновить</button>
      </div>
      <div class="logs panel">
        <div v-if="!logs.length" class="logs-empty">Пока нет записей</div>
        <div v-for="row in logs" :key="row.id" class="log-row">
          <span class="log-action">{{ row.action }}</span>
          <span class="log-target">{{ row.target_id ? `ID ${row.target_id}` : 'все' }}</span>
          <span class="log-admin">adm {{ row.admin_id }}</span>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.admin-view {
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
.gate {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 7px;
  margin-top: 16px;
  padding: 28px 18px;
  border-radius: 20px;
  text-align: center;
}
.gate-mark {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  border: 1px solid rgba(255, 77, 94, 0.45);
  color: #ff8b93;
  font-size: 20px;
  font-weight: 800;
}
.gate b {
  font-size: 15px;
}
.gate p {
  max-width: 260px;
  font-size: 10.5px;
  line-height: 1.45;
  color: var(--ink-400);
}
.block {
  margin-top: 10px;
  padding: 13px;
  border-radius: 18px;
}
.block-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}
.block-icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  flex: none;
  border-radius: 10px;
  border: 1px solid rgba(255, 207, 90, 0.2);
  background: rgba(255, 207, 90, 0.06);
  font-size: 15px;
  font-weight: 800;
  color: var(--gold-300);
}
.block-head h2 {
  font-size: 14px;
  font-weight: 700;
}
.block-head p {
  margin-top: 1px;
  font-size: 9.5px;
  color: var(--ink-400);
}
.two-fields {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}
.btn-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
  margin-top: 10px;
}
.btn-row:has(.btn-danger) {
  grid-template-columns: 1fr 1fr;
}
.btn-row .btn {
  font-size: 10px;
  letter-spacing: 0.06em;
}
.broadcast-btn {
  width: 100%;
  margin-top: 10px;
}
.input {
  height: 44px;
}
.textarea {
  height: auto;
  min-height: 88px;
  padding: 10px 12px;
  resize: vertical;
  font-family: inherit;
  font-size: 12px;
  line-height: 1.45;
}
.notice-line {
  margin-top: 8px;
  font-size: 10px;
  line-height: 1.45;
  color: var(--gold-200);
}
.block-foot {
  display: block;
  margin-top: 8px;
  font-size: 8.5px;
  line-height: 1.5;
  color: var(--ink-500);
}
.refresh-btn {
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--gold-300);
}
.logs {
  overflow: hidden;
  border-radius: 16px;
}
.logs-empty {
  padding: 16px;
  font-size: 10px;
  text-align: center;
  color: var(--ink-500);
}
.log-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 11px;
  font-size: 10px;
}
.log-row + .log-row {
  border-top: 1px solid rgba(255, 207, 90, 0.07);
}
.log-action {
  font-weight: 700;
  color: var(--gold-200);
}
.log-target {
  color: var(--ink-300);
}
.log-admin {
  margin-left: auto;
  font-size: 9px;
  color: var(--ink-500);
}
</style>
