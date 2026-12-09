import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    name: 'home',
    component: () => import('@/views/HomeView.vue'),
    meta: { title: 'Jackpot Casino' },
  },
  {
    path: '/earn',
    name: 'earn',
    component: () => import('@/views/EarnView.vue'),
    meta: { title: 'Заработать — Jackpot Casino' },
  },
  {
    path: '/deposit',
    name: 'deposit',
    component: () => import('@/views/DepositView.vue'),
    meta: { title: 'Пополнить — Jackpot Casino' },
  },
  {
    path: '/profile',
    name: 'profile',
    component: () => import('@/views/ProfileView.vue'),
    meta: { title: 'Мой аккаунт — Jackpot Casino' },
  },
  {
    path: '/admin',
    name: 'admin',
    component: () => import('@/views/AdminView.vue'),
    meta: { title: 'Админ — Jackpot Casino' },
  },
  {
    path: '/history',
    name: 'history',
    component: () => import('@/views/HistoryView.vue'),
    meta: { title: 'История — Jackpot Casino' },
  },
  {
    path: '/inventory',
    name: 'inventory',
    component: () => import('@/views/InventoryView.vue'),
    meta: { title: 'Инвентарь — Jackpot Casino' },
  },
  {
    path: '/cases',
    name: 'cases',
    component: () => import('@/views/CasesView.vue'),
    meta: { title: 'Кейсы — Jackpot Casino' },
  },
  {
    path: '/crash',
    name: 'crash',
    component: () => import('@/views/CrashView.vue'),
    meta: { title: 'Краш — Jackpot Casino' },
  },
  {
    path: '/plinko',
    name: 'plinko',
    component: () => import('@/views/PlinkoView.vue'),
    meta: { title: 'Плинко — Jackpot Casino' },
  },
  {
    path: '/upgrade',
    name: 'upgrade',
    component: () => import('@/views/UpgradeView.vue'),
    meta: { title: 'Апгрейд — Jackpot Casino' },
  },
  {
    path: '/mines',
    name: 'mines',
    component: () => import('@/views/MinesView.vue'),
    meta: { title: 'Мины — Jackpot Casino' },
  },
  {
    path: '/slots',
    name: 'slots',
    component: () => import('@/views/SlotsView.vue'),
    meta: { title: 'Слоты — Jackpot Casino' },
  },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior() {
    return { top: 0 }
  },
})

router.afterEach((to) => {
  document.title = to.meta?.title || 'Jackpot Casino'
})

export default router
