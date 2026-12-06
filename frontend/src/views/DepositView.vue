<template>
  <div class="deposit-view">
    <h1>Пополнение</h1>
    <p>Пополнение от 300 звезд</p>
    
    <div class="amounts">
      <button v-for="amount in [300, 750, 1000, 3000, 5000]" :key="amount" @click="deposit(amount)">
        {{ amount }} ★
      </button>
    </div>
    
    <div class="custom-amount">
      <input v-model="customAmount" type="number" placeholder="Своя сумма (300-3000)" />
      <button @click="deposit(customAmount)">Пополнить</button>
    </div>
    
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="success" class="success">{{ success }}</div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { userApi } from '@/lib/api'

const customAmount = ref('')
const error = ref('')
const success = ref('')

async function deposit(amount) {
  error.value = ''
  success.value = ''
  
  const total = Number(amount)
  if (isNaN(total) || total < 300) {
    error.value = 'Минимальная сумма 300 звезд'
    return
  }

  try {
    const invoice = await userApi.createDepositInvoice(total)
    if (invoice?.status === 'invoice_sent') {
      success.value = 'Счёт отправлен в чат! Перейдите в бота, чтобы оплатить.'
    } else {
      error.value = 'Не удалось создать счёт'
    }
  } catch (e) {
    error.value = 'Ошибка при создании счёта'
  }
}
</script>

<style scoped>
.deposit-view { padding: 20px; color: white; }
.amounts { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin: 20px 0; }
button { padding: 10px; border-radius: 8px; border: none; background: #333; color: white; cursor: pointer; }
.custom-amount { display: flex; gap: 10px; margin-bottom: 20px; }
input { padding: 10px; border-radius: 8px; border: none; background: #222; color: white; flex: 1; }
.error { color: #ff5555; margin-top: 10px; }
.success { color: #55ff55; margin-top: 10px; }
</style>
