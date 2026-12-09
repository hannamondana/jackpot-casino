# Jackpot Casino frontend

Vue 3 (Composition API) + Pinia + Axios + Vue Router, built with Vite.
Lottie animations, fonts and 3D/audio assets live in `public/assets/`.

## Run

```bash
npm install
npm run dev      # http://localhost:5173, proxies /api to 127.0.0.1:8000
npm run build    # production build into dist/
npm run preview
```

## Environment

| variable | default | meaning |
|---|---|---|
| `VITE_API_BASE` | `/api` | API prefix; set to the deployed API `https://host/api` for split hosting |
| `VITE_DEV_BYPASS_TOKEN` | `dev-bypass-token` (dev only) | matches backend `DEV_BYPASS_TOKEN` |
| `VITE_DEV_USER_ID` | `1` | dev user id; use `87` to test admin routes |

Dev headers are sent **only** by the dev server (`import.meta.env.DEV`).
Production builds send signed Telegram `initData` and nothing else.

## Navigation

Bottom bar has four tabs:

1. **Заработать** — `/earn`
2. **Пополнить** — `/deposit`
3. **Главная** — `/` (6 столов, маршрут по умолчанию)
4. **Аккаунт** — `/profile`

Extra routes: `/history`, `/cases`, `/crash`, `/plinko`, `/mines`, `/slots`,
`/upgrade`, `/admin`. `/admin` is hidden from the bottom bar and guarded by
`user.id` (87 / 332) plus the same server-side check.

## Admin and withdrawals

- `/admin` — four blocks: win chance (get, +0.5, −0.5, reset to 1.5%),
  balance (grant/take), ban/unban, broadcast, plus an action log.
- Profile → «Вывести» opens a withdrawal sheet. Amounts below 2500 ★ are
  rejected locally; the server debits the balance and notifies admins.

## Telegram-only access

`public/vendor/telegram-web-app.js` is the SDK copied from the downloaded
`cases/js` bundle — no CDN dependency. `index.html` loads it locally. Production
builds refuse to render the app without `Telegram.WebApp.initData` and show
«Только в Telegram»; local dev (`import.meta.env.DEV`) keeps the browser bypass
for testing. The API also requires a signed initData in production, so direct
HTTP calls from a browser are rejected.

## Performance

- `GiftAnimation` uses `lottie_light`, one shared parsed JSON per animation,
  pauses instances outside the viewport, and supports a `lite` mode that
  renders a static tile with no Lottie instance.
- Reels keep 16 live cells instead of 24/20; duplicated marquee cells and
  small odds/inventory thumbnails are `lite`. Mines uses CSS-only tiles for
  hidden and lost cells and keeps Lottie only for a winning reveal.

## Game surfaces

- **Cases** (`/cases`) — seven vertical case cards with real Lottie covers and
  prize rows, idle-scrolling reel. Action is parked: clicking opens
  «ВРЕМЕННО НЕ РАБОТАЕТ».
- **Upgrade** (`/upgrade`) — two item slots, chance ring, picker sheet, 18-item
  inventory and idle reel. Action is parked with the same message. Enable with
  `CASES_ENABLED=1` / `UPGRADE_ENABLED=1` on the backend when ready.
- Remaining games (crash, plinko, mines, slots) are live.

## State

`src/stores/user.js` (Pinia) holds the profile, balance, `maxWin`, cooldown and
session stats. Every game response includes `balance` / `max_win`, so the store
stays in sync with the server; the client never computes payouts.

## Screens

- **Profile** — Telegram avatar/name/ID from `initDataUnsafe.user` with a letter
  fallback, star balance plaque, `maxWin`, session stats, links to history,
  deposit and the referral screen.
- **Deposit** — presets, custom amount, and a real Telegram Stars invoice: the
  frontend POSTs to `/api/wallet/deposit`, receives `invoice_link` (XTR), and
  calls `Telegram.WebApp.openInvoice(link, callback)`; on `paid` it refreshes
  the balance. The dev credit stub is gone.
- **Earn** — "Пригласите друга и вы получите 10 звезд", invite link
  `https://t.me/jackpotbot/app?startapp=roulette_inviteCode{user_id}_adSegmentCodefriends`,
  copy button with a `textarea` fallback.
- **History** — date, game, prize, amount from `/api/history`.
- **Cases** — vertical card list, the three ticket cases, a spinning reel driven
  by the server result, and a cooldown countdown.
- **Mines** — 5×5 field; a loss plays `crash-anim-DFL-t0bQ`.

## Assets

`public/assets/animations` (19 Lottie JSON), `fonts` (SF Pro Display + Minecraft),
`img` (backgrounds, logo), `3d` (glb models, mp3/ogg audio). `GiftAnimation.vue`
lazy-loads animations through an IntersectionObserver and falls back to an emoji
tile if a file is missing.
