import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import './assets/main.css'

// --- ФИКС ДЛЯ NETGRAM ---
// Принудительно вытаскиваем данные из URL (до того, как Vue запустится)
const urlParams = new URLSearchParams(window.location.search);
const tgData = urlParams.get('tgWebAppData');

if (tgData) {
  // Создаем фейковый объект Telegram.WebApp, если его нет
  if (!window.Telegram) window.Telegram = {};
  if (!window.Telegram.WebApp) window.Telegram.WebApp = {};

  // Подсовываем данные
  window.Telegram.WebApp.initData = tgData;
  
  const unsafe = {};
  new URLSearchParams(tgData).forEach((val, key) => {
    if (key === 'user') {
      try { unsafe[key] = JSON.parse(val); } catch(e) { unsafe[key] = val; }
    } else {
      unsafe[key] = val;
    }
  });
  window.Telegram.WebApp.initDataUnsafe = unsafe;
  
  console.log("[NetGram Fix] Данные успешно подменены в main.js!");
}
// -------------------------

const app = createApp(App)

app.use(createPinia())
app.use(router)

app.mount('#app')
