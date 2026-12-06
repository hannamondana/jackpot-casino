import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    name: 'home',
    component: () => import('@/views/HomeView.vue'),
    meta: { title: 'JACKPOT CASINO' },
  },
  {
    path: '/earn',
    name: 'earn',
    component: () => import('@/views/EarnView.vue'),
    meta: { title: 'Заработать — JACKPOT CASINO' },
  },
  {
    path: '/deposit',
    name: 'deposit',
    component: () => import('@/views/DepositView.vue'),
    meta: { title: 'Пополнить — JACKPOT CASINO' },
  },
  {
    path: '/profile',
    name: 'profile',
    component: () => import('@/views/ProfileView.vue'),
    meta: { title: 'Мой аккаунт — JACKPOT CASINO' },
  },
  {
    path: '/admin',
    name: 'admin',
    component: () => import('@/views/AdminView.vue'),
    meta: { title: 'Админ — JACKPOT CASINO' },
  },
  {
    path: '/history',
    name: 'history',
    component: () => import('@/views/HistoryView.vue'),
    meta: { title: 'История — JACKPOT CASINO' },
  },
  {
    path: '/cases',
    name: 'cases',
    component: () => import('@/views/CasesView.vue'),
    meta: { title: 'Кейсы — JACKPOT CASINO' },
  },
  {
    path: '/crash',
    name: 'crash',
    component: () => import('@/views/CrashView.vue'),
    meta: { title: 'Краш — JACKPOT CASINO' },
  },
  {
    path: '/plinko',
    name: 'plinko',
    component: () => import('@/views/PlinkoView.vue'),
    meta: { title: 'Плинко — JACKPOT CASINO' },
  },
  {
    path: '/upgrade',
    name: 'upgrade',
    component: () => import('@/views/UpgradeView.vue'),
    meta: { title: 'Апгрейд — JACKPOT CASINO' },
  },
  {
    path: '/mines',
    name: 'mines',
    component: () => import('@/views/MinesView.vue'),
    meta: { title: 'Мины — JACKPOT CASINO' },
  },
  {
    path: '/slots',
    name: 'slots',
    component: () => import('@/views/SlotsView.vue'),
    meta: { title: 'Слоты — JACKPOT CASINO' },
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
  document.title = to.meta?.title || 'JACKPOT CASINO'
})

export default router
