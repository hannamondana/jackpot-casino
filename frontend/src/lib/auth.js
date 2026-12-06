export function telegramWebApp() {
  return window?.Telegram?.WebApp ?? null
}

export function telegramUser() {
  return telegramWebApp()?.initDataUnsafe?.user ?? null
}

export function getInitData() {
  const app = telegramWebApp();
  
  // 1. Пробуем стандартный способ (после решетки #)
  if (app?.initData) {
    return app.initData;
  }

  // 2. Костыль для NetGram (данные в URL после знака ?)
  const urlParams = new URLSearchParams(window.location.search);
  const tgData = urlParams.get('tgWebAppData');
  
  if (tgData) {
    // Принудительно сохраняем данные в объект WebApp
    if (app && !app.initData) {
      Object.defineProperty(app, 'initData', { value: tgData, writable: false });
      
      const unsafe = {};
      new URLSearchParams(tgData).forEach((val, key) => {
        if (key === 'user') {
          try { unsafe[key] = JSON.parse(val); } catch(e) { unsafe[key] = val; }
        } else {
          unsafe[key] = val;
        }
      });
      Object.defineProperty(app, 'initDataUnsafe', { value: unsafe, writable: false });
      console.log("[NetGram Hack] initData восстановлен из URL!");
    }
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
    
    // Вызываем getInitData, чтобы сработал костыль (подменил данные)
    getInitData()
  } catch {
    /* running outside Telegram */
  }
}
