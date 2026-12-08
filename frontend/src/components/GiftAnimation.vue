<script setup>
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import lottie from 'lottie-web/build/player/lottie_light.js'
import { giftMeta } from '@/lib/giftMeta'

const props = defineProps({
  name: { type: String, required: true },
  loop: { type: Boolean, default: true },
  autoplay: { type: Boolean, default: true },
  speed: { type: Number, default: 1 },
  eager: { type: Boolean, default: false },
  fit: { type: String, default: 'meet' },
  // lite = static fallback tile, no Lottie instance at all.
  lite: { type: Boolean, default: false },
  paused: { type: Boolean, default: false },
})

const emit = defineEmits(['ready', 'fail'])

const host = ref(null)
const holder = ref(null)
const visible = ref(props.eager)
const loaded = ref(false)
const failed = ref(false)

const animation = shallowRef(null)
let observer = null
let disposed = false

const meta = computed(() => giftMeta(props.name))

const dataCache = new Map()

function fetchAnimationData(name) {
  if (dataCache.has(name)) return dataCache.get(name)
  const base = import.meta.env.BASE_URL || '/'
  const request = fetch(`${base}assets/animations/${name}.json`, { cache: 'force-cache' })
    .then((response) => {
      if (!response.ok) throw new Error(`lottie ${response.status}`)
      return response.json()
    })
    .catch((error) => {
      dataCache.delete(name)
      throw error
    })
  dataCache.set(name, request)
  return request
}

function destroyAnimation() {
  if (animation.value) {
    try {
      animation.value.destroy()
    } catch {
      /* already gone */
    }
    animation.value = null
  }
  loaded.value = false
}

function syncPlayback() {
  if (!animation.value) return
  if (props.paused || !visible.value) animation.value.pause()
  else animation.value.play()
}

async function mountAnimation() {
  if (disposed || props.lite || !holder.value || !visible.value || animation.value || failed.value) return
  const name = props.name
  try {
    const data = await fetchAnimationData(name)
    if (disposed || !holder.value || props.name !== name || animation.value) return
    animation.value = lottie.loadAnimation({
      container: holder.value,
      renderer: 'svg',
      loop: props.loop,
      autoplay: props.autoplay && !props.paused,
      animationData: data,
      rendererSettings: {
        preserveAspectRatio: `xMidYMid ${props.fit}`,
        progressiveLoad: true,
        hideOnTransparent: true,
      },
    })
    animation.value.setSpeed(props.speed)
    animation.value.addEventListener('DOMLoaded', () => {
      loaded.value = true
      syncPlayback()
      emit('ready', name)
    })
    animation.value.addEventListener('data_failed', () => {
      failed.value = true
      emit('fail', name)
    })
  } catch {
    failed.value = true
    emit('fail', name)
  }
}

function setupObserver() {
  if (props.lite || props.eager || typeof IntersectionObserver === 'undefined') {
    visible.value = true
    if (!props.lite) mountAnimation()
    return
  }
  observer = new IntersectionObserver(
    (entries) => {
      const entry = entries[entries.length - 1]
      if (!entry) return
      if (entry.isIntersecting) {
        visible.value = true
        if (!animation.value && !failed.value) mountAnimation()
        else syncPlayback()
      } else {
        visible.value = false
        syncPlayback()
      }
    },
    { rootMargin: '80px 120px', threshold: 0.01 },
  )
  if (host.value) observer.observe(host.value)
}

watch(
  () => props.name,
  () => {
    destroyAnimation()
    loaded.value = false
    failed.value = false
    if (visible.value && !props.lite) mountAnimation()
  },
)

watch(
  () => props.speed,
  (value) => {
    if (animation.value) animation.value.setSpeed(value)
  },
)

watch(
  () => props.paused,
  () => syncPlayback(),
)

watch(
  () => props.lite,
  (value) => {
    if (value) destroyAnimation()
    else if (visible.value) mountAnimation()
  },
)

onMounted(() => {
  setupObserver()
})

onBeforeUnmount(() => {
  disposed = true
  observer?.disconnect()
  observer = null
  destroyAnimation()
})
</script>

<template>
  <div ref="host" class="gift-animation" :class="[`tier-${meta.tier}`, { 'is-lite': lite }]">
    <div ref="holder" class="lottie-holder" aria-hidden="true"></div>

    <div v-if="!loaded" class="gift-fallback" :class="{ shimmer: !failed && !lite }">
      <span class="fallback-glyph">{{ meta.emoji }}</span>
      <span v-if="failed" class="fallback-label">{{ meta.label }}</span>
    </div>

    <span class="sr-only">{{ meta.label }}</span>
  </div>
</template>

<style scoped>
.gift-animation {
  position: relative;
  width: 100%;
  height: 100%;
  display: grid;
  place-items: center;
  isolation: isolate;
}
.lottie-holder {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
}
.lottie-holder :deep(svg) {
  width: 100%;
  height: 100%;
  overflow: visible;
}
.gift-fallback {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  pointer-events: none;
}
.gift-fallback.shimmer::after {
  content: '';
  position: absolute;
  inset: 12%;
  border-radius: 50%;
  background: radial-gradient(circle, color-mix(in srgb, var(--tier, #ffcf5a) 22%, transparent), transparent 70%);
  animation: pulse-soft 1.4s ease-in-out infinite;
}
.fallback-glyph {
  font-size: 18px;
  line-height: 1;
  filter: drop-shadow(0 4px 10px rgba(0, 0, 0, 0.55));
}
.is-lite .fallback-glyph {
  font-size: 28px;
}
.fallback-label {
  max-width: 90%;
  overflow: hidden;
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--ink-300);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  margin: -1px;
  padding: 0;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  border: 0;
}
@keyframes pulse-soft {
  50% {
    opacity: 0.45;
    transform: scale(0.88);
  }
}
@media (prefers-reduced-motion: reduce) {
  .gift-fallback.shimmer::after {
    animation: none;
  }
}
</style>
