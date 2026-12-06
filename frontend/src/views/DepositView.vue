<script setup>
import { computed, ref } from 'vue'
import { useUserStore } from '@/stores/user'
import { userApi } from '@/lib/api'
import { formatStars } from '@/lib/format'
import { telegramWebApp } from '@/lib/auth'

const user = useUserStore()

const presets = [300, 750, 1000, 3000, 5000]
const preset = ref(300)
const custom = ref(300)
const loading = ref(false)
const error = ref('')
const success = ref('')

const amount = computed(() => {
  if (preset.value !== null) return preset.value
  const value = Math.round(Number(custom.value) || 300)
  return Math.min(3000, Math.max(300, value))
})

function choosePreset(value) {
  preset.value = value
  custom.value = value
  error.value = ''
  success.value = ''
}

function onCustomInput(event) {
  preset.value = null
  const raw = Number(event.target.value)
  custom.value = Number.isFinite(raw) ? raw : 300
  error.value = ''
}

function normalizeCustom() {
  custom.value = Math.min(3000, Math.max(300, Math.round(Number(custom.value) || 300)))
}

async function pay() {
  if (loading.value) return
  error.value = ''
  success.value = ''
  const total = amount.value
  if (total < 300) {
    error.value = 'Минимальное пополнение — 300 звёзд'
    return
  }
  if (total > 5000) {
    error.value = 'Максимальное пополнение — 5000 звёзд'
    return
  }

  loading.value = true
  try {
    const app = telegramWebApp()
    if (!app || typeof app.openInvoice !== 'function') {
      error.value = 'Откройте пополнение внутри Telegram Mini App'
      return
    }

    const invoice = await userApi.createDepositInvoice(total)
    if (!invoice?.invoice_link) {
      error.value = 'Бэкенд не вернул ссылку на счёт'
      return
    }

    app.openInvoice(invoice.invoice_link, async (status) => {
      if (status === 'paid') {
        success.value = `Оплачено ${formatStars(total)} ★. Обновляем баланс…`
        error.value = ''
        await user.fetchMe().catch(() => {})
      } else if (status === 'cancelled') {
        error.value = 'Оплата отменена'
      } else {
        error.value = `Статус оплаты: ${status || 'неизвестен'}`
      }
    })
  } catch (requestError) {
    error.value = requestError?.message || 'Не удалось создать счёт'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="page deposit-view">
    <header class="view-head">
      <div>
        <p class="eyebrow">Jackpot Casino · касса</p>
        <h1 class="page-title">Пополнение от 300 звезд</h1>
        <p class="page-sub">Звёзды Telegram зачисляются на баланс казино и работают на всех столах.</p>
      </div>
      <div class="head-balance">
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M12 3.3 14.7 9l6.2.7-4.6 4.2 1.2 6.1L12 17l-5.5 3 1.2-6.1-4.6-4.2L9.3 9z" fill="url(#depStar)" />
          <defs>
            <linearGradient id="depStar" x1="5" y1="3" x2="19" y2="21" gradientUnits="userSpaceOnUse">
              <stop stop-color="#fff6d4" />
              <stop offset=".5" stop-color="#ffd76b" />
              <stop offset="1" stop-color="#f4a10d" />
            </linearGradient>
          </defs>
        </svg>
        <b>{{ formatStars(user.balance) }}</b>
      </div>
    </header>

    <section class="panel deposit-panel">
      <div class="deposit-head">
        <span class="eyebrow">Выберите пакет</span>
        <span class="chip">Stars</span>
      </div>

      <div class="preset-grid">
        <button
          v-for="value in presets"
          :key="value"
          type="button"
          class="preset"
          :class="{ active: preset === value }"
          :disabled="loading"
          @click="choosePreset(value)"
        >
          <span class="preset-star">★</span>
          <b>{{ formatStars(value) }}</b>
          <small>звёзд</small>
        </button>
      </div>

      <div class="custom-block">
        <label class="custom-label" for="deposit-custom">Своя сумма</label>
        <div class="custom-row">
          <span class="coin-star">★</span>
          <input
            id="deposit-custom"
            class="input custom-input"
            type="number"
            inputmode="numeric"
            min="300"
            max="3000"
            step="50"
            :value="custom"
            :disabled="loading"
            @input="onCustomInput"
            @blur="normalizeCustom"
          />
          <span class="custom-hint">300–3 000</span>
        </div>
        <p class="custom-note">Своя сумма ограничена тремя тысячами звёзд.</p>
      </div>

      <div class="pay-summary">
        <span>К оплате</span>
        <b>{{ formatStars(amount) }} ★</b>
      </div>

      <button class="btn btn-gold btn-block" type="button" :disabled="loading" @click="pay">
        <span v-if="loading" class="spinner-dot"></span>
        <span>{{ loading ? 'Выставляем счёт…' : `Пополнить на ${formatStars(amount)} ★` }}</span>
      </button>

      <p v-if="success" class="deposit-success">{{ success }}</p>
      <p v-if="error" class="deposit-error">{{ error }}</p>

      <div class="deposit-warning">
        <span class="warning-icon" aria-hidden="true">!</span>
        <p>Максимум 3 тысячи. Ставить можно до 2 тысяч. Шанс на выигрыш: 1.5%</p>
      </div>
    </section>

    <div class="section-head">
      <h2>Как проходит оплата</h2>
      <span>3 шага</span>
    </div>
    <ol class="deposit-steps">
      <li><span>01</span><p>Выберите пакет или введите сумму.</p></li>
      <li><span>02</span><p>Подтвердите счёт в Telegram Stars.</p></li>
      <li><span>03</span><p>Звёзды придут на баланс JACKPOT CASINO.</p></li>
    </ol>

    <p class="deposit-footnote">
      Бэкенд создаёт счёт через aiogram createInvoiceLink (валюта XTR). Баланс меняет только
      подтверждённый платёж — обработчик successful_payment в боте.
    </p>
  </div>
</template>

<style scoped>
.deposit-view {
  padding-top: 10px;
}
.view-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}
.view-head .page-title {
  font-size: 23px;
  line-height: 1.1;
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
.head-balance svg {
  width: 14px;
  height: 14px;
}

.deposit-panel {
  margin-top: 16px;
  padding: 14px;
  border-radius: 22px;
}
.deposit-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.preset-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
  margin-top: 10px;
}
.preset {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
  padding: 11px 6px 9px;
  border-radius: 13px;
  border: 1px solid rgba(255, 207, 90, 0.12);
  background: linear-gradient(180deg, rgba(45, 30, 12, 0.7), rgba(12, 8, 3, 0.86));
  transition: all 0.16s;
}
.preset:hover:not(:disabled) {
  border-color: rgba(255, 207, 90, 0.4);
  transform: translateY(-1px);
}
.preset.active {
  border-color: var(--gold-400);
  background:
    radial-gradient(80% 70% at 50% 0%, rgba(255, 207, 90, 0.18), transparent 70%),
    linear-gradient(180deg, rgba(70, 47, 14, 0.9), rgba(20, 13, 4, 0.92));
  box-shadow: 0 0 16px rgba(255, 190, 40, 0.16);
}
.preset-star {
  font-size: 11px;
  color: var(--gold-400);
  line-height: 1;
}
.preset b {
  font-size: 15px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--gold-100);
}
.preset small {
  font-size: 7.5px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--ink-500);
}

.custom-block {
  margin-top: 14px;
}
.custom-label {
  display: block;
  margin-bottom: 5px;
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.custom-row {
  position: relative;
  display: flex;
  align-items: center;
}
.coin-star {
  position: absolute;
  left: 13px;
  z-index: 2;
  font-size: 13px;
  color: var(--gold-400);
}
.custom-input {
  height: 48px;
  padding-left: 31px;
  padding-right: 74px;
  font-size: 16px;
}
.custom-hint {
  position: absolute;
  right: 12px;
  font-size: 8.5px;
  letter-spacing: 0.06em;
  color: var(--ink-500);
}
.custom-note {
  margin-top: 4px;
  font-size: 8.5px;
  color: var(--ink-500);
}

.pay-summary {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  margin: 13px 0 9px;
  padding: 9px 11px;
  border-radius: 11px;
  background: rgba(255, 207, 90, 0.05);
  border: 1px solid rgba(255, 207, 90, 0.1);
}
.pay-summary span {
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.pay-summary b {
  font-size: 19px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--gold-200);
}
.deposit-success {
  margin-top: 9px;
  padding: 8px 10px;
  border-radius: 9px;
  border: 1px solid rgba(61, 220, 151, 0.3);
  background: rgba(61, 220, 151, 0.08);
  font-size: 10px;
  line-height: 1.4;
  color: #a9f4d1;
}
.deposit-error {
  margin-top: 9px;
  padding: 8px 10px;
  border-radius: 9px;
  border: 1px solid rgba(255, 77, 94, 0.3);
  background: rgba(255, 77, 94, 0.08);
  font-size: 10px;
  color: #ffb9be;
}

.deposit-warning {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: 12px;
  padding: 9px 10px;
  border-radius: 11px;
  border: 1px solid rgba(255, 170, 30, 0.2);
  background: rgba(255, 170, 30, 0.05);
}
.warning-icon {
  display: grid;
  place-items: center;
  width: 15px;
  height: 15px;
  flex: none;
  border-radius: 50%;
  border: 1px solid rgba(255, 190, 40, 0.5);
  font-size: 9px;
  font-weight: 800;
  color: var(--gold-300);
}
.deposit-warning p {
  font-size: 9px;
  line-height: 1.45;
  color: var(--ink-300);
}

.deposit-steps {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.deposit-steps li {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 11px;
  border-radius: 12px;
  border: 1px solid rgba(255, 207, 90, 0.07);
  background: rgba(255, 255, 255, 0.02);
}
.deposit-steps span {
  font-size: 12px;
  font-weight: 800;
  color: var(--gold-500);
}
.deposit-steps p {
  font-size: 10px;
  color: var(--ink-300);
}
.deposit-footnote {
  margin: 13px 3px 0;
  font-size: 9px;
  line-height: 1.5;
  color: var(--ink-500);
}

@media (max-width: 360px) {
  .preset-grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .head-balance {
    display: none;
  }
}
</style>
