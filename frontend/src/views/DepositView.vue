<template>
  <div class="page deposit-view">
    <header class="view-head">
      <div>
        <p class="eyebrow">Jackpot Casino · Кошелёк</p>
        <h1 class="page-title">Пополнение</h1>
        <p class="page-sub">Telegram Stars или NFT-подарок через @jackpotcas.</p>
      </div>
    </header>

    <section class="panel deposit-card">
      <div class="deposit-head">
        <div>
          <b>Telegram Stars</b>
          <span>Счёт приходит в чат бота, от 300 ★ до 5000 ★.</span>
        </div>
        <span class="pill">XTR</span>
      </div>

      <div class="amounts">
        <button
          v-for="amount in [300, 750, 1000, 3000, 5000]"
          :key="amount"
          type="button"
          :disabled="starsBusy"
          @click="depositStars(amount)"
        >
          {{ amount }} ★
        </button>
      </div>

      <div class="custom-amount">
        <input
          v-model="customAmount"
          type="number"
          min="300"
          max="5000"
          inputmode="numeric"
          placeholder="Своя сумма (300–5000)"
        />
        <button type="button" :disabled="starsBusy" @click="depositStars(customAmount)">Пополнить</button>
      </div>
    </section>

    <section class="panel gift-card">
      <div class="deposit-head">
        <div>
          <b>NFT-подарок</b>
          <span>Передайте подарок боту с кодом — звёзды зачислятся автоматически.</span>
        </div>
        <span class="pill pill-gift">NFT</span>
      </div>

      <div v-if="!giftCode" class="gift-action">
        <button type="button" class="btn btn-gold" :disabled="giftBusy" @click="createGiftCode">
          {{ giftBusy ? 'Создаём код…' : 'Получить код для подарка' }}
        </button>
        <p class="hint">Код действует 24 часа. На баланз зачисляется оценочная стоимость подарка по каталогу NetGram.</p>
      </div>

      <div v-else class="gift-code-box">
        <div class="code-row">
          <span class="code-label">Комментарий к подарку</span>
          <b class="code-value">#{{ giftCode.code }}</b>
          <button type="button" class="btn btn-ghost btn-sm" @click="copyCode">Копировать</button>
        </div>
        <ol class="gift-steps">
          <li>Напишите <a :href="`https://t.me/${giftCode.bot.replace('@', '')}`" target="_blank" rel="noreferrer">{{ giftCode.bot }}</a>.</li>
          <li>Передайте NFT-подарок и укажите комментарий <b>#{{ giftCode.code }}</b>.</li>
          <li>Дождитесь ✅ и перезайдите в приложение.</li>
        </ol>
        <button type="button" class="btn btn-ghost btn-sm" @click="createGiftCode" :disabled="giftBusy">
          {{ giftBusy ? 'Обновляем…' : 'Создать новый код' }}
        </button>
      </div>
    </section>

    <p v-if="error" class="error-line">{{ error }}</p>
    <p v-if="success" class="success-line">{{ success }}</p>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { userApi } from '@/lib/api'
import { useUserStore } from '@/stores/user'
import { formatStars } from '@/lib/format'

const user = useUserStore()
const customAmount = ref('')
const error = ref('')
const success = ref('')
const starsBusy = ref(false)
const giftBusy = ref(false)
const giftCode = ref(null)

function notify(message, isError = false) {
  if (isError) {
    error.value = message
    success.value = ''
  } else {
    success.value = message
    error.value = ''
  }
}

async function depositStars(amount) {
  error.value = ''
  success.value = ''
  const total = Math.round(Number(amount))
  if (!Number.isFinite(total) || total < 300 || total > 5000) {
    notify('Сумма должна быть от 300 до 5000 звёзд', true)
    return
  }

  starsBusy.value = true
  try {
    const invoice = await userApi.createDepositInvoice(total)
    if (invoice?.status === 'invoice_sent') {
      notify(`Счёт на ${formatStars(total)} ★ отправлен в чат! Оплатите его в боте.`)
      customAmount.value = ''
    } else {
      notify('Не удалось создать счёт', true)
    }
  } catch (requestError) {
    notify(requestError?.message || 'Ошибка при создании счёта', true)
  } finally {
    starsBusy.value = false
  }
}

async function createGiftCode() {
  error.value = ''
  success.value = ''
  giftBusy.value = true
  try {
    giftCode.value = await userApi.createGiftPaymentCode()
    notify('Код создан. Отправьте NFT-подарок с этим комментарием.')
  } catch (requestError) {
    notify(requestError?.message || 'Не удалось создать код оплаты', true)
  } finally {
    giftBusy.value = false
  }
}

async function copyCode() {
  if (!giftCode.value?.comment) return
  try {
    await navigator.clipboard.writeText(giftCode.value.comment)
    notify('Комментарий скопирован.')
  } catch {
    notify('Не удалось скопировать — скопируйте вручную.', true)
  }
}
</script>

<style scoped>
.deposit-view {
  padding-top: 10px;
}
.view-head {
  margin-bottom: 14px;
}
.deposit-card,
.gift-card {
  padding: 14px;
  border-radius: 20px;
  margin-bottom: 12px;
}
.deposit-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
}
.deposit-head b {
  display: block;
  font-size: 15px;
}
.deposit-head span {
  display: block;
  margin-top: 3px;
  font-size: 10.5px;
  line-height: 1.45;
  color: var(--ink-500);
}
.pill {
  flex: none;
  padding: 4px 8px;
  border-radius: 999px;
  border: 1px solid rgba(255, 207, 90, 0.22);
  background: rgba(255, 207, 90, 0.08);
  font-size: 8px;
  font-weight: 800;
  letter-spacing: 0.12em;
  color: var(--gold-300);
}
.pill-gift {
  border-color: rgba(124, 92, 255, 0.3);
  background: rgba(124, 92, 255, 0.12);
  color: #cabdff;
}
.amounts {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}
.amounts button,
.custom-amount button {
  min-height: 42px;
  border: 1px solid rgba(255, 207, 90, 0.16);
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.035);
  color: var(--ink-100);
  font-size: 12px;
  font-weight: 700;
}
.amounts button:active,
.custom-amount button:active {
  transform: scale(0.98);
}
.custom-amount {
  display: flex;
  gap: 8px;
  margin-top: 10px;
}
.custom-amount input {
  min-width: 0;
  flex: 1;
  height: 42px;
  padding: 0 12px;
  border: 1px solid rgba(255, 207, 90, 0.16);
  border-radius: 14px;
  background: rgba(10, 7, 3, 0.65);
  color: var(--ink-100);
  font-size: 12px;
}
.custom-amount input::placeholder {
  color: var(--ink-600);
}
.gift-action {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
}
.gift-action .btn {
  min-width: 220px;
}
.hint {
  font-size: 10px;
  line-height: 1.5;
  color: var(--ink-500);
}
.gift-code-box {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.code-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px;
  border: 1px solid rgba(124, 92, 255, 0.22);
  border-radius: 14px;
  background: rgba(124, 92, 255, 0.07);
}
.code-label {
  flex: 1;
  min-width: 0;
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.code-value {
  font-size: 18px;
  letter-spacing: 0.08em;
  color: #cabdff;
}
.gift-steps {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding-left: 18px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--ink-300);
}
.gift-steps a {
  color: var(--gold-300);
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
@media (max-width: 380px) {
  .amounts {
    grid-template-columns: repeat(2, 1fr);
  }
  .code-row {
    flex-wrap: wrap;
  }
}
</style>
