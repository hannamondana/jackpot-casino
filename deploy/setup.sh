#!/usr/bin/env bash
# Jackpot Casino — Ubuntu 24.04 (ARM или AMD) one-shot setup.
# Запускать от root после копирования кода в /opt/jackpotcasino:
#   sudo bash /opt/jackpotcasino/deploy/setup.sh
set -euo pipefail

APP_DIR=/opt/jackpotcasino
APP_USER=jackpotcasino
DOMAIN="${DOMAIN:-REPLACE_WITH_IP.sslip.io}"

export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y python3 python3-venv python3-pip git curl ca-certificates gnupg ufw

# Node.js 20 (для сборки фронта)
if ! command -v node >/dev/null 2>&1 || [[ "$(node -v)" != v20* ]]; then
  curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
  apt-get install -y nodejs
fi

# Caddy — статический бинарь, без apt-репозитория
if ! command -v caddy >/dev/null 2>&1; then
  CADDY_VER=$(curl -fsSL https://api.github.com/repos/caddyserver/caddy/releases/latest | grep -o '"tag_name": *"[^"]*"' | head -1 | cut -d'"' -f4)
  ARCH=$(uname -m)
  case "$ARCH" in
    aarch64|arm64) CADDY_ARCH=arm64 ;;
    x86_64)        CADDY_ARCH=amd64 ;;
    *) echo "Unsupported arch: $ARCH"; exit 1 ;;
  esac
  curl -fsSL "https://github.com/caddyserver/caddy/releases/download/${CADDY_VER}/caddy_${CADDY_VER#v}_linux_${CADDY_ARCH}.tar.gz" \
    | tar -xz -C /usr/local/bin caddy
  chmod +x /usr/local/bin/caddy
fi

# Пользователь приложения
id -u "$APP_USER" >/dev/null 2>&1 || useradd -r -m -d "$APP_DIR" -s /usr/sbin/nologin "$APP_USER"
chown -R "$APP_USER:$APP_USER" "$APP_DIR"

# Backend venv + deps
cd "$APP_DIR/backend"
sudo -u "$APP_USER" python3 -m venv .venv
sudo -u "$APP_USER" .venv/bin/pip install --upgrade pip -q
sudo -u "$APP_USER" .venv/bin/pip install -q -r requirements.txt

# Frontend build
cd "$APP_DIR/frontend"
sudo -u "$APP_USER" npm ci --no-audit --no-fund
sudo -u "$APP_USER" env VITE_DEV_BYPASS_TOKEN=unused VITE_DEV_USER_ID=1 npm run build

# .env (создаётся один раз — потом правится руками)
if [ ! -f "$APP_DIR/backend/.env" ]; then
  cat > "$APP_DIR/backend/.env" <<EOF
TELEGRAM_BOT_TOKEN=
TELEGRAM_API_BASE=https://api.netgram.su
WEBAPP_URL=https://${DOMAIN}/
DATABASE_URL=sqlite+aiosqlite:///${APP_DIR}/backend/jackpot.db
NODE_ENV=production
CASINO_BOT_USERNAME=jackpotbot
NETGRAM_LOGIN_BOT=jackpotbot
GIFT_ACCOUNT_USERNAME=jackpotcas
GIFT_ACCOUNT_ID=
GIFT_POLL_SECONDS=20
CASES_ENABLED=1
UPGRADE_ENABLED=0
EOF
  chown "$APP_USER:$APP_USER" "$APP_DIR/backend/.env"
  echo ">>> Заполни TELEGRAM_BOT_TOKEN и GIFT_ACCOUNT_ID в $APP_DIR/backend/.env и перезапусти сервис"
fi

# systemd unit
cat > /etc/systemd/system/jackpotcasino.service <<EOF
[Unit]
Description=Jackpot Casino (FastAPI + bot)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$APP_USER
WorkingDirectory=$APP_DIR/backend
ExecStart=$APP_DIR/backend/.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=3
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

# Caddy
mkdir -p /etc/caddy
cat > /etc/caddy/Caddyfile <<EOF
${DOMAIN} {
	reverse_proxy 127.0.0.1:8000
}
EOF
cat > /etc/systemd/system/caddy.service <<'EOF'
[Unit]
Description=Caddy
After=network-online.target

[Service]
Type=simple
ExecStart=/usr/local/bin/caddy run --config /etc/caddy/Caddyfile --adapter caddyfile
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now jackpotcasino caddy
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable || true

echo "=== DONE ==="
echo "1) Впиши TELEGRAM_BOT_TOKEN и GIFT_ACCOUNT_ID в $APP_DIR/backend/.env"
echo "2) systemctl restart jackpotcasino"
echo "3) Проверь: curl https://${DOMAIN}/health"
