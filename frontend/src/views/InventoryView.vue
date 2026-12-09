<script setup>
import { computed, onMounted, ref } from 'vue'
import GiftAnimation from '@/components/GiftAnimation.vue'
import { userApi } from '@/lib/api'
import { useUserStore } from '@/stores/user'
import { formatStars } from '@/lib/format'

const user = useUserStore()
const items = ref([])
const loading = ref(false)
const busy = ref(false)
const error = ref('')
const notice = ref('')

const totalValue = computed(() => items.value.reduce((sum, item) => sum + Number(item.value || 0), 0))

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await userApi.inventory('owned', 300)
    items.value = data.items || []
  } catch (requestError) {
    error.value = requestError?.message || 'Не удалось загрузить инвентарь'
  } finally {
    loading.value = false
  }
}

async function sellAll() {
  if (busy.value || !items.value.length) return
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    const result = await userApi.sellInventory(null)
    notice.value = `Продано подарков: ${result.sold}. Начислено ${formatStars(result.total)} ★`
    await Promise.all([load(), user.fetchMe().catch(() => {})])
  } catch (requestError) {
    error.value = requestError?.message || 'Не удалось продать подарки'
  } finally {
    busy.value = false
  }
}

async function withdrawAll() {
  if (busy.value || !items.value.length) return
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    const result = await userApi.withdrawInventory(null)
    notice.value = `Заявка на вывод отправлена: ${result.withdrawal_pending} подарков. Администратор получит уведомление.`
    await load()
  } catch (requestError) {
    error.value = requestError?.message || 'Не удалось отправить заявку на вывод'
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="page inventory-view">
    <header class="view-head">
      <div>
        <p class="eyebrow">Jackpot Casino · NFT</p>
        <h1 class="page-title">Инвентарь</h1>
        <p class="page-sub">Выигранные подарки из кейсов. Продайте за звёзды или выведите администратору.</p>
      </div>
      <div class="head-balance">
        <span class="coin">★</span>
        <b>{{ formatStars(user.balance) }}</b>
      </div>
    </header>

    <section class="panel inventory-summary">
      <div>
        <span>Подарков</span>
        <b>{{ items.length }}</b>
      </div>
      <div>
        <span>Сумма по каталогу</span>
        <b>{{ formatStars(totalValue) }} ★</b>
      </div>
      <div class="summary-actions">
        <button class="btn btn-ghost btn-sm" type="button" :disabled="busy || !items.length" @click="sellAll">
          Продать все
        </button>
        <button class="btn btn-gold btn-sm" type="button" :disabled="busy || !items.length" @click="withdrawAll">
          Вывести все
        </button>
      </div>
    </section>

    <p v-if="error" class="error-line">{{ error }}</p>
    <p v-if="notice" class="success-line">{{ notice }}</p>

    <div v-if="loading" class="empty panel">Загрузка инвентаря…</div>
    <div v-else-if="!items.length" class="empty panel">
      <b>Инвентарь пуст</b>
      <span>Откройте кейс или пополните баланс NFT-подарком.</span>
      <router-link to="/cases" class="btn btn-gold btn-sm">К кейсам</router-link>
    </div>

    <div v-else class="inventory-grid">
      <article v-for="item in items" :key="item.id" class="panel gift-card">
        <div class="gift-art">
          <GiftAnimation :name="item.art" :speed="0.8" />
        </div>
        <div class="gift-copy">
          <span class="gift-source">{{ item.source || 'inventory' }}</span>
          <b>{{ item.label || item.gift_name }}</b>
          <small>{{ item.gift_name }}</small>
        </div>
        <div class="gift-value">
          <b>{{ formatStars(item.value) }} ★</b>
          <span>{{ item.tier }}</span>
        </div>
      </article>
    </div>
  </div>
</template>

<style scoped>
.inventory-view {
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
  color: var(--gold-200);
  white-space: nowrap;
}
.coin {
  color: var(--gold-400);
  font-size: 11px;
}
.inventory-summary {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  margin-top: 14px;
  padding: 12px;
  border-radius: 18px;
}
.inventory-summary > div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.inventory-summary span {
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.inventory-summary b {
  font-size: 14px;
  color: var(--gold-200);
}
.summary-actions {
  display: flex;
  gap: 8px;
  margin-left: auto;
}
.error-line {
  margin-top: 10px;
  padding: 9px 10px;
  border-radius: 10px;
  border: 1px solid rgba(255, 77, 94, 0.3);
  background: rgba(255, 77, 94, 0.08);
  font-size: 10.5px;
  color: #ffb9be;
}
.success-line {
  margin-top: 10px;
  padding: 9px 10px;
  border-radius: 10px;
  border: 1px solid rgba(61, 220, 151, 0.3);
  background: rgba(61, 220, 151, 0.08);
  font-size: 10.5px;
  color: #a9f4d1;
}
.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  margin-top: 14px;
  padding: 26px 14px;
  border-radius: 18px;
  font-size: 11px;
  color: var(--ink-400);
}
.empty b {
  font-size: 14px;
  color: var(--ink-100);
}
.inventory-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin-top: 12px;
}
.gift-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px;
  border-radius: 16px;
}
.gift-art {
  width: 100%;
  height: 86px;
}
.gift-copy {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}
.gift-source {
  font-size: 7px;
  font-weight: 800;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.gift-copy b {
  overflow: hidden;
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.gift-copy small {
  overflow: hidden;
  font-size: 9px;
  color: var(--ink-500);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.gift-value {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 6px;
  margin-top: auto;
}
.gift-value b {
  font-size: 12px;
  color: var(--gold-200);
}
.gift-value span {
  font-size: 8px;
  text-transform: uppercase;
  color: var(--ink-500);
}
@media (max-width: 380px) {
  .inventory-grid {
    grid-template-columns: 1fr;
  }
  .summary-actions {
    width: 100%;
    margin-left: 0;
  }
}
</style>
