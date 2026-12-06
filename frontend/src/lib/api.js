import axios from 'axios'
import { getInitData, devAuthHeaders } from '@/lib/auth'

const API_BASE = import.meta.env.VITE_API_BASE || '/api'

const client = axios.create({
  baseURL: API_BASE,
  timeout: 20000,
  headers: { 'Content-Type': 'application/json' },
})

client.interceptors.request.use((config) => {
  const initData = getInitData()
  if (initData) config.headers['X-Telegram-Init-Data'] = initData
  const dev = devAuthHeaders()
  for (const [key, value] of Object.entries(dev)) config.headers[key] = value
  return config
})

client.interceptors.response.use(
  (response) => response,
  (error) => {
    const payload = error?.response?.data
    const detail = payload?.detail
    const message =
      (typeof detail === 'string' && detail) ||
      detail?.message ||
      error?.message ||
      'Сеть недоступна'
    const normalized = new Error(message)
    normalized.status = error?.response?.status
    normalized.payload = payload
    normalized.retryAfter = Number(error?.response?.headers?.['retry-after']) || 0
    return Promise.reject(normalized)
  },
)

// Хелпер для генерации UUID (работает в браузере и Telegram WebView)
function makeSeed() {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID()
  }
  // Фолбэк для старых браузеров
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
    const r = Math.random() * 16 | 0, v = c == 'x' ? r : (r & 0x3 | 0x8)
    return v.toString(16)
  })
}

// Обертка для POST-запросов, которая автоматом добавляет client_seed
function postWithSeed(url, payload) {
  return client.post(url, { ...payload, client_seed: makeSeed() }).then((r) => r.data)
}

export const gamesApi = {
  catalog: () => client.get('/games/catalog').then((r) => r.data),
  
  // Все игры, где бэкенд требует client_seed
  case: (payload) => postWithSeed('/games/case', payload),
  crash: (payload) => postWithSeed('/games/crash', payload),
  plinko: (payload) => postWithSeed('/games/plinko', payload),
  upgrade: (payload) => postWithSeed('/games/upgrade', payload),
  mines: (payload) => postWithSeed('/games/mines', payload),
  slots: (payload) => postWithSeed('/games/slots', payload),
  
  // Кэшауты и ревилы (бэкенд принимает только round_id, без seed)
  crashCashout: (payload) => client.post('/games/crash/cashout', payload).then((r) => r.data),
  crashState: (roundId) => client.get(`/games/crash/state/${roundId}`).then((r) => r.data),
  minesReveal: (payload) => client.post('/games/mines/reveal', payload).then((r) => r.data),
  minesCashout: (payload) => client.post('/games/mines/cashout', payload).then((r) => r.data),
  
  health: () => client.get('/games/health').then((r) => r.data),
}

export const userApi = {
  me: () => client.get('/me').then((r) => r.data),
  history: (limit = 50) => client.get('/history', { params: { limit } }).then((r) => r.data),
  createDepositInvoice: (amount) => client.post('/wallet/deposit', { amount }).then((r) => r.data),
  withdraw: (amount) => client.post('/wallet/withdraw', { amount }).then((r) => r.data),
}

export const adminApi = {
  getWinChance: (userId) => client.get('/admin/winchance', { params: { user_id: userId } }).then((r) => r.data),
  setWinChance: (payload) => client.post('/admin/winchance', payload).then((r) => r.data),
  grant: (payload) => client.post('/admin/grant', payload).then((r) => r.data),
  take: (payload) => client.post('/admin/take', payload).then((r) => r.data),
  ban: (payload) => client.post('/admin/ban', payload).then((r) => r.data),
  unban: (payload) => client.post('/admin/unban', payload).then((r) => r.data),
  broadcast: (message) => client.post('/admin/broadcast', { message }).then((r) => r.data),
  logs: (limit = 30) => client.get('/admin/logs', { params: { limit } }).then((r) => r.data),
}

export default client
