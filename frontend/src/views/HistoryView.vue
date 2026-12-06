<script setup>
import { computed, onMounted, ref } from 'vue'
import { userApi } from '@/lib/api'
import { useUserStore } from '@/stores/user'
import { formatDate, formatSignedStars, formatStars, gameLabel } from '@/lib/format'

const user = useUserStore()
const items = ref([])
const loading = ref(true)
const error = ref('')

const totals = computed(() => {
  let spent = 0
  let won = 0
  for (const row of items.value) {
    spent += Number(row.wager) || 0
    won += Number(row.payout) || 0
  }
  return { spent, won }
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await userApi.history(60)
    items.value = Array.isArray(data.items) ? data.items : []
    user.fetchMe().catch(() => {})
  } catch (requestError) {
    error.value = requestError?.message || 'История недоступна'
  } finally {
    loading.value = false
  }
}

function amountClass(row) {
  if (row.game === 'deposit') return 'gold'
  if (Number(row.payout) > Number(row.wager)) return 'win'
  if (Number(row.payout) === 0) return 'loss'
  return 'neutral'
}

function amountText(row) {
  if (Number(row.payout) > 0) return formatSignedStars(row.payout)
  if (Number(row.wager) > 0) return `−${formatStars(row.wager)}`
  return '0'
}

onMounted(load)
</script>

<template>
  <div class="page history-view">
    <header class="view-head">
      <div>
        <router-link to="/profile" class="back-link">← Аккаунт</router-link>
        <p class="eyebrow">Jackpot Casino · журнал</p>
        <h1 class="page-title">История</h1>
        <p class="page-sub">Дата, игра, выпавший подарок и сумма.</p>
      </div>
      <div class="head-balance">
        <span class="star">★</span>
        <b>{{ formatStars(user.balance) }}</b>
      </div>
    </header>

    <div class="history-summary">
      <div class="summary panel">
        <span>Записей</span>
        <b>{{ items.length }}</b>
      </div>
      <div class="summary panel">
        <span>Поставлено</span>
        <b>{{ formatStars(totals.spent) }}</b>
      </div>
      <div class="summary panel">
        <span>Получено</span>
        <b>{{ formatStars(totals.won) }}</b>
      </div>
    </div>

    <div v-if="loading" class="history-loading panel">
      <span class="spinner"></span>
      <p>Поднимаем журнал</p>
    </div>

    <div v-else-if="error" class="history-error panel">
      <p>{{ error }}</p>
      <button class="btn btn-ghost btn-sm" type="button" @click="load">Повторить</button>
    </div>

    <div v-else-if="!items.length" class="history-empty panel">
      <span class="empty-mark">★</span>
      <b>Пока пусто</b>
      <p>Сыграйте раунд — запись появится здесь автоматически.</p>
      <router-link to="/" class="btn btn-gold btn-sm">К столам</router-link>
    </div>

    <ul v-else class="history-list">
      <li v-for="row in items" :key="row.id" class="history-row panel">
        <div class="row-head">
          <span class="game-chip">{{ gameLabel(row.game) }}</span>
          <span class="row-date">{{ formatDate(row.created_at) }}</span>
        </div>
        <div class="row-body">
          <div class="row-prize">
            <b>{{ row.prize || (row.game === 'deposit' ? 'Пополнение' : 'Без приза') }}</b>
            <span v-if="row.wager > 0">ставка {{ formatStars(row.wager) }} ★</span>
            <span v-else-if="row.game === 'referral'">реферальный бонус</span>
            <span v-else>зачисление</span>
          </div>
          <div class="row-amount" :class="amountClass(row)">
            <b>{{ amountText(row) }}</b>
            <span>{{ row.multiplier > 0 ? `×${Number(row.multiplier).toFixed(2)}` : '★' }}</span>
          </div>
        </div>
      </li>
    </ul>

    <button v-if="!loading && items.length" class="btn btn-ghost btn-block refresh" type="button" @click="load">
      Обновить журнал
    </button>
  </div>
</template>

<style scoped>
.history-view {
  padding-top: 10px;
}
.view-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}
.back-link {
  display: inline-block;
  margin-bottom: 8px;
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--ink-400);
}
.head-balance {
  display: inline-flex;
  align-items: center;
  gap: 5px;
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
.head-balance .star {
  color: var(--gold-400);
}
.history-summary {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
  margin-top: 14px;
}
.summary {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 9px 10px;
  border-radius: 12px;
}
.summary span {
  font-size: 7.5px;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.summary b {
  font-size: 14px;
  font-variant-numeric: tabular-nums;
  color: var(--ink-200);
}

.history-loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 9px;
  margin-top: 14px;
  padding: 26px;
  border-radius: 16px;
  font-size: 10px;
  color: var(--ink-400);
}
.history-error {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 14px;
  padding: 14px;
  border-radius: 14px;
  font-size: 11px;
  color: #ffb9be;
}
.history-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  margin-top: 14px;
  padding: 26px 16px;
  border-radius: 18px;
  text-align: center;
}
.empty-mark {
  font-size: 26px;
  color: var(--gold-500);
  opacity: 0.7;
}
.history-empty b {
  font-size: 14px;
}
.history-empty p {
  max-width: 240px;
  margin-bottom: 8px;
  font-size: 10px;
  line-height: 1.45;
  color: var(--ink-400);
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 14px;
}
.history-row {
  padding: 10px 12px;
  border-radius: 14px;
}
.row-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.game-chip {
  padding: 2px 6px;
  border-radius: 6px;
  border: 1px solid rgba(255, 207, 90, 0.16);
  background: rgba(255, 207, 90, 0.05);
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--gold-300);
}
.row-date {
  font-size: 8.5px;
  color: var(--ink-500);
}
.row-body {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 10px;
  margin-top: 6px;
}
.row-prize {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 1px;
}
.row-prize b {
  overflow: hidden;
  font-size: 12px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.row-prize span {
  font-size: 8.5px;
  color: var(--ink-500);
}
.row-amount {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 1px;
  flex: none;
}
.row-amount b {
  font-size: 14px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.row-amount span {
  font-size: 8px;
  color: var(--ink-500);
}
.row-amount.win b {
  color: var(--green);
}
.row-amount.loss b {
  color: #ff8b93;
}
.row-amount.gold b {
  color: var(--gold-200);
}
.row-amount.neutral b {
  color: var(--ink-300);
}
.refresh {
  margin-top: 12px;
  height: 42px;
  font-size: 10px;
}
</style>
