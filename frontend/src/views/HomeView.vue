<script setup>
import { computed } from 'vue'
import GiftAnimation from '@/components/GiftAnimation.vue'
import { useUserStore } from '@/stores/user'
import { formatStars } from '@/lib/format'

const user = useUserStore()

const games = [
  {
    to: '/cases',
    title: 'Кейсы',
    sub: 'Рулетка призов',
    art: 'crash-anim-DFL-t0bQ',
    accent: '#ff5a3c',
    tag: 'HOT',
  },
  {
    to: '/crash',
    title: 'Краш',
    sub: 'Успей забрать',
    art: 'crash-anim-DFL-t0bQ',
    accent: '#ff5a3c',
    tag: 'x250',
  },
  {
    to: '/plinko',
    title: 'Плинко',
    sub: '12 рядов',
    art: 'star-CoPB0XrJ',
    accent: '#57b6ff',
    tag: 'NEW',
  },
  {
    to: '/upgrade',
    title: 'Апгрейд',
    sub: 'Обмен подарков',
    art: 'gold-frog-animation-DXkno6KH',
    accent: '#57b6ff',
    tag: 'x30',
  },
  {
    to: '/mines',
    title: 'Мины',
    sub: '5×5, три мины',
    art: 'minecraft-block-CiRkSOs6',
    accent: '#3ddc97',
    tag: 'x24',
  },
  {
    to: '/slots',
    title: 'Слоты',
    sub: 'Три барабана',
    art: 'slot-machine-sticker-h-Hzp_eD',
    accent: '#de57cc',
    tag: '777',
  },
]

const recent = [
  { who: '23:59', game: 'Кейсы', amount: 12400, art: 'diamonds-animation-H5_uiRtF' },
  { who: 'nordwind', game: 'Краш', amount: 3820, art: 'crash-anim-DFL-t0bQ' },
  { who: 'kuznec', game: 'Слоты', amount: 2500, art: 'slot-machine-sticker-h-Hzp_eD' },
]

const totalWon = computed(() => formatStars(user.stats.won))
const totalRounds = computed(() => user.stats.rounds)
</script>

<template>
  <div class="page home">
    <section class="hero panel">
      <div class="hero-art" aria-hidden="true"></div>
      <div class="hero-inner">
        <div class="hero-top">
          <span class="chip live-chip"><i></i> LIVE TABLE</span>
          <span class="chip chip-muted">6 игр</span>
        </div>
        <h1 class="hero-title gold-text">JACKPOT<br />CASINO</h1>
        <p class="hero-sub">
          Пять дисциплин, один банк. Крути кейс, лови множитель, забирай до взрыва.
        </p>
        <div class="hero-actions">
          <router-link to="/cases" class="btn btn-gold">Открыть кейс</router-link>
          <router-link to="/crash" class="btn btn-ghost">Играть в краш</router-link>
        </div>
        <div class="hero-stats">
          <div>
            <span class="stat-label">Баланс</span>
            <span class="stat-value">{{ formatStars(user.balance) }}</span>
          </div>
          <div>
            <span class="stat-label">Выиграно</span>
            <span class="stat-value">{{ totalWon }}</span>
          </div>
          <div>
            <span class="stat-label">Раунды</span>
            <span class="stat-value">{{ totalRounds }}</span>
          </div>
        </div>
      </div>
    </section>

    <div class="section-head">
      <h2>Столы</h2>
      <span>6 дисциплин</span>
    </div>

    <div class="game-grid">
      <router-link
        v-for="game in games"
        :key="game.to"
        :to="game.to"
        class="game-card panel"
        :style="{ '--accent': game.accent }"
      >
        <div class="game-art">
          <GiftAnimation :name="game.art" :speed="0.85" />
          <span class="game-tag">{{ game.tag }}</span>
        </div>
        <div class="game-info">
          <span class="game-title">{{ game.title }}</span>
          <span class="game-sub">{{ game.sub }}</span>
        </div>
        <span class="game-arrow" aria-hidden="true">→</span>
      </router-link>
    </div>

    <div class="section-head">
      <h2>Последние заносы</h2>
      <span class="live-inline"><i></i> live</span>
    </div>

    <ul class="feed panel">
      <li v-for="row in recent" :key="row.who">
        <div class="feed-art">
          <GiftAnimation :name="row.art" :speed="0.7" />
        </div>
        <div class="feed-who">
          <span>{{ row.who }}</span>
          <small>{{ row.game }}</small>
        </div>
        <div class="feed-amount">
          <b>+{{ formatStars(row.amount) }}</b>
          <small>выигрыш</small>
        </div>
      </li>
    </ul>

    <div class="footnote">
      <span>Jackpot Casino</span>
      <small>демо-режим · виртуальные кредиты</small>
    </div>
  </div>
</template>

<style scoped>
.home {
  padding-bottom: 24px;
}

.hero {
  overflow: hidden;
  padding: 18px 16px 16px;
  border-radius: 26px;
  background:
    radial-gradient(120% 90% at 50% -18%, rgba(255, 170, 30, 0.3), transparent 58%),
    linear-gradient(180deg, #241708 0%, #120b04 58%, #0a0603 100%);
}
.hero::after {
  background:
    repeating-conic-gradient(from 0deg, rgba(255, 207, 90, 0.06) 0deg 8deg, transparent 8deg 16deg),
    radial-gradient(70% 70% at 50% 0%, transparent 40%, rgba(5, 3, 1, 0.6));
  mask-image: radial-gradient(80% 70% at 50% 0%, #000 10%, transparent 72%);
  -webkit-mask-image: radial-gradient(80% 70% at 50% 0%, #000 10%, transparent 72%);
}
.hero-art {
  position: absolute;
  inset: 0;
  background-image: url('/assets/img/roulette-bg-image-CZTNvG9K.webp');
  background-size: cover;
  background-position: center 18%;
  opacity: 0.5;
  mix-blend-mode: luminosity;
  filter: saturate(0.8) contrast(1.1);
}
.hero-art::after {
  content: '';
  position: absolute;
  inset: 0;
  background: radial-gradient(90% 80% at 50% 8%, transparent 6%, rgba(9, 6, 2, 0.86) 68%);
}
.hero-inner {
  position: relative;
  z-index: 2;
}
.hero-top {
  display: flex;
  gap: 6px;
}
.live-chip {
  color: #ffb3ae;
  border-color: rgba(255, 77, 94, 0.3);
  background: rgba(255, 77, 94, 0.08);
  font-size: 9px;
  letter-spacing: 0.16em;
}
.live-chip i,
.live-inline i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #ff4d5e;
  box-shadow: 0 0 8px #ff4d5e;
  animation: live-pulse 1.4s ease-in-out infinite;
}
@keyframes live-pulse {
  50% {
    opacity: 0.3;
    transform: scale(0.7);
  }
}
.hero-title {
  margin: 16px 0 8px;
  font-size: 48px;
  font-weight: 700;
  line-height: 0.92;
  letter-spacing: -0.035em;
  background-size: 220% 100%;
  animation: hero-sheen 7s ease-in-out infinite alternate;
}
@keyframes hero-sheen {
  from {
    background-position: 0% 50%;
  }
  to {
    background-position: 100% 50%;
  }
}
.hero-sub {
  max-width: 330px;
  font-size: 13px;
  line-height: 1.45;
  color: var(--ink-300);
}
.hero-actions {
  display: grid;
  grid-template-columns: 1.1fr 1fr;
  gap: 8px;
  margin-top: 16px;
}
.hero-actions .btn {
  height: 46px;
  padding: 0 12px;
  font-size: 11.5px;
}
.hero-stats {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 1px;
  margin-top: 16px;
  border-radius: 14px;
  overflow: hidden;
  background: rgba(255, 207, 90, 0.1);
}
.hero-stats > div {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 9px 10px;
  background: rgba(8, 6, 2, 0.82);
}
.stat-label {
  font-size: 8.5px;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--ink-500);
}
.stat-value {
  font-size: 14px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--gold-200);
}

.game-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}
.game-card {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px;
  overflow: hidden;
  border-radius: 18px;
  border: 1px solid rgba(255, 207, 90, 0.09);
  background:
    radial-gradient(80% 90% at 12% 0%, color-mix(in srgb, var(--accent) 12%, transparent), transparent 62%),
    linear-gradient(180deg, rgba(34, 23, 10, 0.9), rgba(12, 8, 4, 0.95));
  transition:
    transform 0.16s ease,
    border-color 0.16s ease,
    box-shadow 0.16s ease;
}
.game-card:hover {
  transform: translateY(-2px);
  border-color: color-mix(in srgb, var(--accent) 45%, transparent);
  box-shadow:
    0 14px 30px color-mix(in srgb, var(--accent) 14%, transparent),
    0 0 22px color-mix(in srgb, var(--accent) 10%, transparent);
}
.game-card:first-child {
  grid-column: span 2;
}
.game-card:first-child .game-art {
  width: 78px;
  height: 78px;
}
.game-art {
  position: relative;
  width: 58px;
  height: 58px;
  flex: none;
  border-radius: 13px;
  background: radial-gradient(circle at 50% 30%, rgba(255, 255, 255, 0.08), rgba(0, 0, 0, 0.2));
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.06);
  overflow: hidden;
}
.game-tag {
  position: absolute;
  top: 3px;
  left: 3px;
  z-index: 2;
  padding: 1px 4px;
  border-radius: 4px;
  background: rgba(7, 5, 2, 0.8);
  font-size: 6.5px;
  font-weight: 800;
  letter-spacing: 0.08em;
  color: var(--accent);
}
.game-info {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
}
.game-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--ink-100);
}
.game-sub {
  overflow: hidden;
  font-size: 10px;
  color: var(--ink-400);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.game-arrow {
  margin-left: auto;
  font-size: 15px;
  color: var(--accent);
  opacity: 0.75;
  transition: transform 0.16s ease, opacity 0.16s ease;
}
.game-card:hover .game-arrow {
  transform: translateX(3px);
  opacity: 1;
}

.live-inline {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--ink-400);
}

.feed {
  overflow: hidden;
  border-radius: 18px;
}
.feed li {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 12px;
}
.feed li + li {
  border-top: 1px solid rgba(255, 207, 90, 0.08);
}
.feed-art {
  width: 30px;
  height: 30px;
  flex: none;
}
.feed-who {
  display: flex;
  flex-direction: column;
  gap: 1px;
}
.feed-who span {
  font-size: 12px;
  font-weight: 600;
}
.feed-who small {
  font-size: 9px;
  color: var(--ink-500);
}
.feed-amount {
  display: flex;
  margin-left: auto;
  flex-direction: column;
  align-items: flex-end;
  gap: 1px;
}
.feed-amount b {
  font-size: 12px;
  font-weight: 700;
  color: var(--green);
}
.feed-amount small {
  font-size: 8px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--ink-500);
}

.footnote {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  margin: 22px 4px 0;
  padding-top: 12px;
  border-top: 1px solid rgba(255, 207, 90, 0.08);
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.16em;
  color: var(--ink-500);
}
.footnote small {
  font-size: 8px;
  font-weight: 500;
  letter-spacing: 0.04em;
  color: var(--ink-500);
}
</style>
