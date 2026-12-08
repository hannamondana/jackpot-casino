export function telegramWebApp() {
  return window?.Telegram?.WebApp ?? null
}

export function telegramUser() {
  return telegramWebApp()?.initDataUnsafe?.user ?? null
}

export function getInitData() {
  const app = telegramWebApp();
  
  // 1. Пробуем стандартный способ
  if (app?.initData) {
    return app.initData;
  }

  // 2. Костыль для NetGram (данные в URL)
  const urlParams = new URLSearchParams(window.location.search);
  const tgData = urlParams.get('tgWebAppData');
  
  if (tgData) {
    return tgData;
  }

  return '';
}

export function isLocalhost() {
  const host = window.location.hostname
  return host === 'localhost' || host === '127.0.0.1' || host === '::1' || host === '[::1]'
}

export function devAuthHeaders() {
  if (!import.meta.env.DEV && !isLocalhost()) return {}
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
    try {
      app.requestFullscreen?.()
    } catch (e) {
      /* client does not support fullscreen */
    }
    app.setHeaderColor?.('#0b0703')
    app.setBackgroundColor?.('#0b0703')
  } catch (e) {
    /* running outside Telegram */
  }
}
