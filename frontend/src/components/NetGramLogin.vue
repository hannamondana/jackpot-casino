<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'

const host = ref(null)
let script = null

const botUsername = import.meta.env.VITE_NETGRAM_LOGIN_BOT || 'jackpotcas'

function loadWidget() {
  if (!host.value || script) return
  script = document.createElement('script')
  script.async = true
  script.src = 'https://oauth.netgram.su/js/telegram-widget.js'
  script.setAttribute('data-telegram-login', botUsername)
  script.setAttribute('data-size', 'large')
  script.setAttribute('data-onauth', 'onNetGramAuth(user)')
  script.setAttribute('data-request-access', 'write')
  host.value.appendChild(script)
}

onMounted(loadWidget)
onBeforeUnmount(() => {
  script?.remove()
  script = null
})
</script>

<template>
  <div ref="host" class="netgram-login"></div>
</template>

<style scoped>
.netgram-login {
  display: flex;
  justify-content: center;
  margin: 14px 0 4px;
  min-height: 44px;
}
.netgram-login :deep(iframe) {
  border-radius: 12px;
}
</style>
