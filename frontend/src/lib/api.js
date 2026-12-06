import axios from 'axios'
import { getInitData, devAuthHeaders } from '@/lib/auth'

const API_BASE = import.meta.env.VITE_API_BASE || '/api'

const client = axios.create({
  baseURL: API_BASE,
  timeout: 20000,
  headers: { 'Content-Type': 'application/json' },
})

// Endpoints that the backend refuses without an idempotency key.
const SEEDED_ENDPOINTS = new Set([
  '/games/case',
  '/games/crash',
  '/games/plinko',
  '/games/mines',
  '/games/slots',
  '/games/upgrade',
  '/wallet/withdraw',
])
const SEED_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

client.interceptors.request.use((config) => {
  if (config.method === 'post' && SEEDED_ENDPOINTS.has(config.url)) {
    const seed = config.data?.client_seed
    if (typeof seed !== 'string' || !SEED_RE.test(seed)) {
      // Never let a request leave without client_seed.
      return Promise.reject(new Error('Внутренняя ошибка: нет client_seed'))
    }
  }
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
    const status = error?.response?.status
    let message =
      (typeof detail === 'string' && detail) ||
      detail?.message ||
      error?.message ||
      'Сеть недоступна'
    if (status === 429 && typeof detail === 'string' && detail.startsWith('Слишком много')) {
      message = 'Слишком много запросов, подождите 10 секунд'
    } else if (status === 409 && typeof detail === 'string' && detail.includes('client_seed')) {
      message = 'Запрос уже обработан'
    }
    const normalized = new Error(message)
    normalized.status = status
    normalized.payload = payload
    normalized.retryAfter = Number(error?.response?.headers?.['retry-after']) || 0
    return Promise.reject(normalized)
  },
)

export const gamesApi = {
  catalog: () => client.get('/games/catalog').then((r) => r.data),
  case: (payload) => client.post('/games/case', payload).then((r) => r.data),
  crash: (payload) => client.post('/games/crash', payload).then((r) => r.data),
  crashState: (roundId) => client.get(`/games/crash/state/${roundId}`).then((r) => r.data),
  crashCashout: (payload) => client.post('/games/crash/cashout', payload).then((r) => r.data),
  plinko: (payload) => client.post('/games/plinko', payload).then((r) => r.data),
  upgrade: (payload) => client.post('/games/upgrade', payload).then((r) => r.data),
  mines: (payload) => client.post('/games/mines', payload).then((r) => r.data),
  minesReveal: (payload) => client.post('/games/mines/reveal', payload).then((r) => r.data),
  minesCashout: (payload) => client.post('/games/mines/cashout', payload).then((r) => r.data),
  slots: (payload) => client.post('/games/slots', payload).then((r) => r.data),
  health: () => client.get('/games/health').then((r) => r.data),
}

export const userApi = {
  me: () => client.get('/me').then((r) => r.data),
  history: (limit = 50) => client.get('/history', { params: { limit } }).then((r) => r.data),
  createDepositInvoice: (amount) => client.post('/wallet/deposit', { amount }).then((r) => r.data),
  withdraw: (amount, clientSeed) =>
    client.post('/wallet/withdraw', { amount, client_seed: clientSeed }).then((r) => r.data),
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
