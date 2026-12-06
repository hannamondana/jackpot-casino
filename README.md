# JACKPOT CASINO — полный пакет

Готовый проект: Vue 3 Mini App + FastAPI/SQLAlchemy async + aiogram 3 (NetGram).
Папка содержит **все файлы**, включая `node_modules`, `.venv`, собранный `dist`,
ассеты, БД и README каждого модуля. Можно запускать без установки зависимостей.

## Состав

```
JACKPOT CASINO/
  frontend/     Vue 3 + Pinia + Axios + Vite, Lottie-ассеты, собранный dist
  backend/      FastAPI, SQLAlchemy async, aiogram 3, SQLite/Postgres, smoke_test.py
```

## Запуск

### Backend (порт 8000)

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Бот (NetGram):

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.bot.main
```

### Frontend (порт 5173)

```powershell
cd frontend
npm.cmd run dev
```

Продакшен-сборка уже лежит в `frontend/dist`; пересборка:

```powershell
cd frontend
npm.cmd run build
```

## Переменные окружения

- `backend/.env.example` — `TELEGRAM_BOT_TOKEN`, `WEBAPP_URL`, `DATABASE_URL`,
  `DEV_BYPASS_TOKEN`, `CORS_ORIGINS`, `CASES_ENABLED`, `UPGRADE_ENABLED`.
- `frontend/.env.example` — `VITE_API_BASE`, `VITE_DEV_BYPASS_TOKEN`,
  `VITE_DEV_USER_ID`.

## Доступ и безопасность

- Админ-панель: `/admin` и команда `/admin` в боте — только ID **87** и **332**.
- В проде (`VERCEL` или `NODE_ENV=production`) dev-токен игнорируется,
  API требует подписанный Telegram `initData`.
- Mini App в проде открывается только из Telegram: без `initData` показывается
  экран «Только в Telegram». SDK лежит локально в `frontend/public/vendor/telegram-web-app.js`.
- Локально в dev работает обход через `X-Dev-Token` / `X-Dev-User-Id`.

## Состояние игр

- Живые: краш, плинко, мины, слоты.
- Заморожены: кейсы и апгрейд (флаги `CASES_ENABLED=0`, `UPGRADE_ENABLED=0`);
  экраны есть, по действию показывается «ВРЕМЕННО НЕ РАБОТАЕТ».

## Проверки

```powershell
cd backend
.\.venv\Scripts\python.exe smoke_test.py

cd ..\frontend
npm.cmd run build
```

Подробности — в `backend/README.md` и `frontend/README.md`.
