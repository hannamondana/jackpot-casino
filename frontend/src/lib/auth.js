export function telegramWebApp() {
  return window?.Telegram?.WebApp ?? null
}

export function telegramUser() {
  return telegramWebApp()?.initDataUnsafe?.user ?? null
}

export function getInitData() {
  const app = telegramWebApp();
  
  // 1. Пробуем взять данные из объекта
  if (app?.initData) {
    return app.initData;
  }

  // 2. Если нет — вытаскиваем прямо из URL (для NetGram)
  const urlParams = new URLSearchParams(window.location.search);
  const tgData = urlParams.get('tgWebAppData');
  
  if (tgData) {
    return tgData;
  }

  return '';
}

export function devAuthHeaders() {
  if (!import.meta.env.DEV) return {}
  const token = import.meta.env.VITE_DEV_BYPASS_TOKEN || 'dev-bypass-token'
  const userId = import.meta.env.VITE_DEV_USER_ID || '1'
  return {
    'X-Dev-Token': token,
    'X-Dev-User-Id': String(userId),
  }
}

export function initTelegram() {
  const app = telegramWebApp()
  if (!app) return
  try {
    app.ready()
    app.expand()
    app.setHeaderColor?.('#0b0703')
    app.setBackgroundColor?.('#0b0703')
  } catch (e) {
    /* running outside Telegram */
  }
}
