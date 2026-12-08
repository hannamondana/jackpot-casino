import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    name: 'home',
    component: () => import('@/views/HomeView.vue'),
    meta: { title: 'StatsCasino' },
  },
  {
    path: '/earn',
    name: 'earn',
    component: () => import('@/views/EarnView.vue'),
    meta: { title: 'Заработать — StatsCasino' },
  },
  {
    path: '/deposit',
    name: 'deposit',
    component: () => import('@/views/DepositView.vue'),
    meta: { title: 'Пополнить — StatsCasino' },
  },
  {
    path: '/profile',
    name: 'profile',
    component: () => import('@/views/ProfileView.vue'),
    meta: { title: 'Мой аккаунт — StatsCasino' },
  },
  {
    path: '/admin',
    name: 'admin',
    component: () => import('@/views/AdminView.vue'),
    meta: { title: 'Админ — StatsCasino' },
  },
  {
    path: '/history',
    name: 'history',
    component: () => import('@/views/HistoryView.vue'),
    meta: { title: 'История — StatsCasino' },
  },
  {
    path: '/cases',
    name: 'cases',
    component: () => import('@/views/CasesView.vue'),
    meta: { title: 'Кейсы — StatsCasino' },
  },
  {
    path: '/crash',
    name: 'crash',
    component: () => import('@/views/CrashView.vue'),
    meta: { title: 'Краш — StatsCasino' },
  },
  {
    path: '/plinko',
    name: 'plinko',
    component: () => import('@/views/PlinkoView.vue'),
    meta: { title: 'Плинко — StatsCasino' },
  },
  {
    path: '/upgrade',
    name: 'upgrade',
    component: () => import('@/views/UpgradeView.vue'),
    meta: { title: 'Апгрейд — StatsCasino' },
  },
  {
    path: '/mines',
    name: 'mines',
    component: () => import('@/views/MinesView.vue'),
    meta: { title: 'Мины — StatsCasino' },
  },
  {
    path: '/slots',
    name: 'slots',
    component: () => import('@/views/SlotsView.vue'),
    meta: { title: 'Слоты — StatsCasino' },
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
  document.title = to.meta?.title || 'StatsCasino'
})

export default router
