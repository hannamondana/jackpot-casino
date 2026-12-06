import { defineStore } from 'pinia'
import { userApi } from '@/lib/api'
import { telegramUser } from '@/lib/auth'

export const useUserStore = defineStore('user', {
  state: () => ({
    id: null,
    firstName: 'Игрок',
    lastName: '',
    username: '',
    photoUrl: '',
    balance: 0,
    maxWin: 0,
    wagerRequired: 0,
    wagerCurrent: 0,
    isBanned: false,
    cooldownUntil: 0,
    stats: { rounds: 0, wagered: 0, won: 0 },
    devMode: false,
    loaded: false,
    loading: false,
    error: '',
  }),
  getters: {
    displayName: (state) => state.firstName || 'Игрок',
    avatarUrl: (state) => state.photoUrl || '',
    initials: (state) => (state.firstName || 'J').slice(0, 1).toUpperCase(),
    hasTelegram: () => Boolean(window?.Telegram?.WebApp?.initDataUnsafe?.user),
  },
  actions: {
    hydrate(payload) {
      if (!payload) return
      const tg = telegramUser()
      this.id = payload.id ?? tg?.id ?? null
      this.firstName = tg?.first_name || payload.first_name || 'Игрок'
      this.lastName = tg?.last_name || payload.last_name || ''
      this.username = tg?.username || payload.username || ''
      this.photoUrl = tg?.photo_url || payload.photo_url || ''
      this.balance = Number(payload.balance) || 0
      this.maxWin = Number(payload.max_win) || 0
      this.wagerRequired = Number(payload.wager_required) || 0
      this.wagerCurrent = Number(payload.wager_current) || 0
      this.isBanned = Boolean(payload.is_banned)
      this.devMode = Boolean(payload.dev_mode)
      this.cooldownUntil = payload.cooldown_until ? Date.parse(payload.cooldown_until) || 0 : 0
      if (payload.stats) {
        this.stats = {
          rounds: Number(payload.stats.rounds) || 0,
          wagered: Number(payload.stats.wagered) || 0,
          won: Number(payload.stats.won) || 0,
        }
      }
      this.loaded = true
      this.error = ''
    },
    applyWallet(payload) {
      if (!payload) return
      if (payload.balance !== undefined) this.balance = Number(payload.balance) || 0
      if (payload.max_win !== undefined) this.maxWin = Number(payload.max_win) || 0
      if (payload.wager_required !== undefined) this.wagerRequired = Number(payload.wager_required) || 0
      if (payload.wager_current !== undefined) this.wagerCurrent = Number(payload.wager_current) || 0
      if (payload.cooldown_until !== undefined) {
        this.cooldownUntil = payload.cooldown_until ? Date.parse(payload.cooldown_until) || 0 : 0
      }
    },
    async fetchMe() {
      this.loading = true
      try {
        const data = await userApi.me()
        this.hydrate(data)
        return data
      } catch (error) {
        this.error = error?.message || 'API недоступен'
        const tg = telegramUser()
        if (tg) {
          this.id = tg.id
          this.firstName = tg.first_name || 'Игрок'
          this.lastName = tg.last_name || ''
          this.username = tg.username || ''
          this.photoUrl = tg.photo_url || ''
        }
        throw error
      } finally {
        this.loading = false
      }
    },
  },
})