<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()

const items = [
  {
    to: '/earn',
    label: 'Заработать',
    icon: 'M4 8h16v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2zM4 8l2-3h12l2 3M12 12v5M9.5 14.5h5',
  },
  {
    to: '/deposit',
    label: 'Пополнить',
    icon: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 8v8M8 12h8',
  },
  {
    to: '/inventory',
    label: 'Инвентарь',
    icon: 'M4 8h16v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2zM4 8l2-3h12l2 3M9 13h6',
  },
  {
    to: '/',
    label: 'Главная',
    icon: 'M4 10.5 12 4l8 6.5V20a1 1 0 0 1-1 1h-4.6v-6h-4.8v6H5a1 1 0 0 1-1-1z',
  },
  {
    to: '/profile',
    label: 'Аккаунт',
    icon: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4.5 21a7.5 7.5 0 0 1 15 0',
  },
]

const activePath = computed(() => route.path)
</script>

<template>
  <nav class="bottom-nav" aria-label="Основная навигация">
    <div class="nav-track nav-track-5">
      <router-link
        v-for="item in items"
        :key="item.to"
        :to="item.to"
        class="nav-item"
        :class="{ active: activePath === item.to }"
        :aria-label="item.label"
      >
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
          <path :d="item.icon" />
        </svg>
        <span>{{ item.label }}</span>
      </router-link>
    </div>
  </nav>
</template>

<style scoped>
.nav-track-5 {
  grid-template-columns: repeat(5, 1fr);
}
.nav-item span {
  font-size: 9px;
}
</style>
